-- Load raw files
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('data/orders.csv', header=true, types={'created_at':'VARCHAR','is_test':'BOOLEAN'});
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('data/stores.csv', header=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('data/customers.csv', header=true);
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('data/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/cost_rider_by_hour.csv', header=true);

-- Step 1: one time zone (IST = UTC + 5:30) and one spelling per city
CREATE OR REPLACE TABLE std AS
SELECT * EXCLUDE (city, created_at),
  CASE WHEN created_at LIKE '%Z'
       THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
       ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS created_ist,
  CASE lower(trim(city))
       WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
       WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
       WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
       WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city
FROM raw;

-- Step 2: remove test orders
CREATE OR REPLACE TABLE no_test AS SELECT * FROM std WHERE NOT is_test;

-- Step 3: one row per order_id + status (copies differ only in time zone / city spelling)
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM no_test
QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system) = 1;

-- Step 4: attach refunds (order_id + '-R') to their parent order
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id, '-R$', '') AS order_id, -sum(gmv) AS refund
FROM dedup WHERE status = 'REFUNDED' GROUP BY 1;

-- Step 5: delivered orders with costs. Launch = 2026-09-28 00:00 IST.
CREATE OR REPLACE TABLE orders AS
WITH d AS (
  SELECT o.order_id, o.customer_id, o.store_id, o.city, o.created_ist, o.gmv, o.discount, o.delivery_fee,
         o.promo_code, o.promised_minutes, o.delivered_minutes,
         hour(o.created_ist) AS hr,
         CASE WHEN hour(o.created_ist) < 4 THEN 'night' ELSE 'day' END AS period,
         o.created_ist >= TIMESTAMP '2026-09-28' AS since_launch,
         date_trunc('week', o.created_ist)::DATE AS week,
         coalesce(r.refund, 0) AS refund, e.experiment_group, s.night_enabled
  FROM dedup o
  LEFT JOIN refunds r USING (order_id)
  LEFT JOIN experiment e USING (customer_id)
  LEFT JOIN stores s USING (store_id)
  WHERE o.status = 'DELIVERED'),
n AS (  -- orders in each store-night, to spread the night store cost
  SELECT store_id, created_ist::DATE AS dt, count(*) AS k
  FROM d WHERE period='night' AND since_launch AND night_enabled GROUP BY 1,2)
SELECT d.*, 0.22*(d.gmv-d.discount) + d.delivery_fee AS net_revenue,
       rc.rider_cost_per_order AS rider_cost, 7.0 AS packaging_cost,
       coalesce(2300.0/n.k, 0) AS store_cost,
       0.22*(d.gmv-d.discount) + d.delivery_fee - rc.rider_cost_per_order - 7.0 - coalesce(2300.0/n.k,0) AS cm
FROM d
JOIN rider_cost rc ON rc.hour = d.hr
LEFT JOIN n ON n.store_id=d.store_id AND n.dt=d.created_ist::DATE AND d.period='night' AND d.since_launch;

-- Store-nights with no orders still cost money (checked: see query Q6)
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, t.dt::DATE AS dt, 2300.0 AS cost
FROM stores s,
     generate_series(DATE '2026-09-28', (SELECT max(created_ist)::DATE FROM no_test WHERE status='DELIVERED'), INTERVAL 1 DAY) t(dt)
WHERE s.night_enabled;
