-- name: q01_delivered_orders
SELECT count(*) AS delivered_orders FROM orders;

-- name: q02_net_gmv_by_city
SELECT rank() OVER (ORDER BY sum(gmv - refund) DESC) AS rank, city,
       round(sum(gmv), 2) AS gmv, round(sum(refund), 2) AS refunds, round(sum(gmv - refund), 2) AS net_gmv
FROM orders WHERE since_launch GROUP BY city ORDER BY rank;

-- name: q03_night_share
SELECT sum(is_night) AS night_orders, count(*) AS orders, round(100.0 * avg(is_night), 2) AS night_share_pct
FROM orders WHERE since_launch;

-- name: q04_aov
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, round(avg(gmv), 2) AS aov
FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;

-- name: q05_on_time
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, round(100.0 * avg(on_time), 2) AS on_time_pct,
       round(100.0 * avg(delivered_minutes <= 10), 2) AS within_10_min_pct,
       round(100.0 * avg(delivered_minutes <= 15), 2) AS within_15_min_pct,
       round(avg(delivered_minutes), 2) AS avg_minutes
FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;

-- name: q06_cm_per_order
WITH o AS (
  SELECT is_night, count(*) AS n, sum(net_revenue) AS rev, sum(rider_cost) AS rider,
         sum(packaging_cost) AS pack, sum(refund) AS refunds
  FROM orders WHERE since_launch GROUP BY is_night
),
s AS (SELECT sum(cost) AS cost FROM night_store_cost)
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       round(rev / n, 2) AS net_revenue, round(rider / n, 2) AS rider, round(pack / n, 2) AS packaging,
       round(CASE is_night WHEN 1 THEN s.cost ELSE 0 END / n, 2) AS store,
       round((rev - rider - pack - CASE is_night WHEN 1 THEN s.cost ELSE 0 END) / n, 2) AS cm_per_order,
       round((rev - rider - pack - CASE is_night WHEN 1 THEN s.cost ELSE 0 END - refunds) / n, 2) AS cm_if_refunds_deducted
FROM o CROSS JOIN s ORDER BY is_night DESC;

-- name: q07_night_cm_by_city
WITH o AS (
  SELECT city, count(*) AS n, sum(net_revenue - rider_cost - packaging_cost) AS variable_cm
  FROM orders WHERE since_launch AND is_night GROUP BY city
),
s AS (SELECT city, sum(cost) AS cost FROM night_store_cost GROUP BY city)
SELECT o.city, o.n AS night_orders, round(variable_cm / o.n, 2) AS before_store_cost,
       round(s.cost / o.n, 2) AS store_cost, round((variable_cm - s.cost) / o.n, 2) AS cm_per_night_order
FROM o JOIN s USING (city) ORDER BY cm_per_night_order;

-- name: q08_night_repeat
WITH c AS (SELECT customer_id, count(*) AS n FROM orders WHERE since_launch AND is_night GROUP BY customer_id)
SELECT count(*) AS night_customers, sum(n >= 2) AS repeaters, round(100.0 * avg(n >= 2), 2) AS night_repeat_pct FROM c;

-- name: q09_refund_rate
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       round(sum(refund), 2) AS refunded, round(sum(gmv), 2) AS gmv,
       round(100.0 * sum(refund) / sum(gmv), 2) AS refund_rate_pct
FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;

-- name: q10_duplicates_removed
SELECT (SELECT count(*) FROM norm) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed,
       (SELECT count(*) FROM norm WHERE status <> 'REFUNDED') - (SELECT count(*) FROM dedup WHERE status <> 'REFUNDED') AS duplicate_order_rows,
       (SELECT count(*) FROM norm WHERE status = 'REFUNDED') - (SELECT count(*) FROM dedup WHERE status = 'REFUNDED') AS duplicate_refund_rows;

-- name: q11_utc_rows
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- name: q12_experiment_frequency
WITH a AS (SELECT experiment_group, count(*) AS users FROM experiment_assignment GROUP BY 1),
o AS (SELECT experiment_group, count(*) AS night_orders FROM orders WHERE since_launch AND is_night GROUP BY 1),
t AS (SELECT a.experiment_group, users, night_orders, 1.0 * night_orders / users AS per_user FROM a JOIN o USING (experiment_group))
SELECT experiment_group, users, night_orders, round(per_user, 4) AS night_orders_per_user,
       round(100.0 * (per_user / (SELECT per_user FROM t WHERE experiment_group = 'control') - 1), 2) AS lift_pct
FROM t ORDER BY experiment_group DESC;
