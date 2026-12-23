-- M2a: margin per order by hour band, since launch (night store cost included)
SELECT CASE WHEN hr<4 THEN '00-04' WHEN hr<6 THEN '04-06' WHEN hr<12 THEN '06-12' WHEN hr<18 THEN '12-18' WHEN hr<22 THEN '18-22' ELSE '22-24' END AS hour_band,
  count(*) AS orders, round(avg(gmv),1) AS gmv, round(avg(discount),1) AS discount, round(avg(net_revenue),1) AS net_revenue,
  round(avg(rider_cost),1) AS rider, round(avg(packaging_cost),1) AS packaging, round(avg(store_cost),1) AS store, round(avg(cm),2) AS cm
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1;

-- M2b: margin per order by city and period
SELECT city, period, count(*) AS orders, round(avg(gmv),1) AS gmv, round(avg(net_revenue),1) AS net_revenue,
  round(avg(rider_cost),1) AS rider, round(avg(store_cost),1) AS store, round(avg(cm),2) AS cm
FROM orders WHERE since_launch GROUP BY 1,2 ORDER BY 1,2 DESC;

-- M2c: night totals and sensitivity to refunds
SELECT period, round(sum(cm)) AS total_cm, round(avg(cm),2) AS cm,
  round(avg(cm - 0.22*refund),2) AS cm_less_margin_on_refunds, round(avg(cm - refund),2) AS cm_less_full_refunds,
  round(avg(cm + store_cost),2) AS cm_before_store
FROM orders WHERE since_launch GROUP BY 1;

-- M2d: night margin by group (delivery fee)
SELECT experiment_group, count(*) AS orders, round(avg(delivery_fee),2) AS fee, round(avg(gmv),1) AS gmv, round(avg(discount),2) AS discount,
  round(avg(cm),2) AS cm, round(sum(cm)) AS total_cm
FROM orders WHERE since_launch AND period='night' GROUP BY 1;

-- M2e: weekly trend
SELECT week, count(*) FILTER (period='night') AS night_orders, round(100.0*count(*) FILTER (period='night')/count(*),2) AS night_share,
  round(avg(cm) FILTER (period='night'),2) AS night_cm, round(avg(cm) FILTER (period='day'),2) AS day_cm, count(*) FILTER (period='day') AS day_orders
FROM orders GROUP BY 1 ORDER BY 1;

-- M2f: night margin by store (orders needed per night to break even)
WITH s AS (SELECT store_id, city, count(*)/56.0 AS orders_per_night, avg(net_revenue-rider_cost-packaging_cost) AS unit_margin, sum(cm) AS total_cm
  FROM orders WHERE since_launch AND period='night' GROUP BY 1,2)
SELECT *, 2300/nullif(unit_margin,0) AS breakeven_orders FROM s ORDER BY total_cm;

-- M2g: promo use
SELECT period, coalesce(promo_code,'none') AS promo, experiment_group, count(*) AS n, round(avg(discount),1) AS discount FROM orders WHERE since_launch GROUP BY ALL ORDER BY ALL;
