-- Q1 Delivered orders after cleaning
SELECT count(*) AS delivered_orders FROM orders;

-- Q2 Net GMV (GMV - refunds) by city since launch, ranked
SELECT city, round(sum(gmv - refund),2) AS net_gmv,
       rank() OVER (ORDER BY sum(gmv - refund) DESC) AS rnk
FROM orders WHERE since_launch GROUP BY city ORDER BY rnk;

-- Q3 Night share of orders since launch (%)
SELECT round(100.0*count(*) FILTER (period='night')/count(*),2) AS night_share_pct FROM orders WHERE since_launch;

-- Q4 AOV (GMV) since launch
SELECT period, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY period ORDER BY period DESC;

-- Q5 On-time % since launch
SELECT period, round(100.0*avg((delivered_minutes <= promised_minutes)::INT),2) AS on_time_pct
FROM orders WHERE since_launch GROUP BY period ORDER BY period DESC;

-- Q6 Contribution margin per order since launch (night store cost = every store-night)
WITH store_total AS (SELECT sum(cost) AS c FROM store_nights),
x AS (SELECT period, count(*) AS n, sum(net_revenue - rider_cost - packaging_cost) AS before_store
      FROM orders WHERE since_launch GROUP BY period)
SELECT period, round((before_store - CASE WHEN period='night' THEN c ELSE 0 END)/n, 2) AS cm_per_order
FROM x, store_total ORDER BY period DESC;

-- Q7 Night contribution margin per order by city (most negative first)
WITH sc AS (SELECT city, sum(cost) AS c FROM store_nights GROUP BY city),
x AS (SELECT city, count(*) AS n, sum(net_revenue - rider_cost - packaging_cost) AS m
      FROM orders WHERE since_launch AND period='night' GROUP BY city)
SELECT city, round((m - c)/n, 2) AS night_cm_per_order FROM x JOIN sc USING (city) ORDER BY 2;

-- Q8 Night repeat rate since launch
SELECT round(100.0*count(*) FILTER (n>=2)/count(*),2) AS night_repeat_pct
FROM (SELECT customer_id, count(*) AS n FROM orders WHERE since_launch AND period='night' GROUP BY 1);

-- Q9 Refund rate (% of GMV) since launch
SELECT period, round(100.0*sum(refund)/sum(gmv),2) AS refund_rate_pct
FROM orders WHERE since_launch GROUP BY period ORDER BY period DESC;

-- Q10 Duplicate order rows removed (test orders removed first)
SELECT (SELECT count(*) FROM no_test) - (SELECT count(*) FROM dedup) AS duplicates_removed;

-- Q11 Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';

-- Q12 Night orders per assigned user since launch, and lift
WITH u AS (SELECT experiment_group, count(*) AS users FROM experiment GROUP BY 1),
n AS (SELECT experiment_group, count(*) AS orders FROM orders WHERE since_launch AND period='night' GROUP BY 1),
x AS (SELECT experiment_group, orders, users, orders::DOUBLE/users AS per_user FROM u JOIN n USING (experiment_group))
SELECT f.per_user AS free_delivery, c.per_user AS control, round(100*(f.per_user/c.per_user-1),2) AS lift_pct
FROM x f, x c WHERE f.experiment_group='free_delivery' AND c.experiment_group='control';
