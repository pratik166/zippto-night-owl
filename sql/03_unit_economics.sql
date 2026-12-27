-- name: cm_by_hour_band_city  (since launch; store cost includes store-nights with no orders, there are none if counts match)
SELECT city,
       CASE WHEN hour < 4 THEN '00-04 night' WHEN hour < 6 THEN '04-06' WHEN hour < 12 THEN '06-12'
            WHEN hour < 18 THEN '12-18' WHEN hour < 22 THEN '18-22' ELSE '22-24' END AS hour_band,
       count(*) AS orders, round(avg(gmv), 2) AS gmv, round(avg(discount), 2) AS discount,
       round(avg(net_revenue), 2) AS net_revenue, round(avg(rider_cost), 2) AS rider,
       round(avg(packaging_cost), 2) AS packaging, round(avg(store_cost), 2) AS store,
       round(avg(net_revenue - rider_cost - packaging_cost - store_cost), 2) AS cm_per_order
FROM orders WHERE since_launch GROUP BY 1, 2 ORDER BY 1, 2;

-- name: night_cm_by_group
SELECT experiment_group, count(*) AS orders, round(avg(gmv), 2) AS aov, round(avg(net_revenue), 2) AS net_revenue,
       round(avg(net_revenue - rider_cost - packaging_cost), 2) AS before_store_cost,
       round(avg(net_revenue - rider_cost - packaging_cost - store_cost), 2) AS cm_per_order
FROM orders WHERE since_launch AND is_night GROUP BY 1;

-- name: night_by_store
SELECT s.store_id, s.city, count(*) AS night_orders, round(1.0 * count(*) / s.nights, 1) AS orders_per_night,
       round(sum(net_revenue - rider_cost - packaging_cost) / count(*), 2) AS before_store_cost,
       round(sum(net_revenue - rider_cost - packaging_cost) - s.cost, 0) AS total_cm
FROM orders o JOIN night_store_cost s USING (store_id) WHERE since_launch AND is_night
GROUP BY s.store_id ORDER BY total_cm;

-- name: night_by_week
SELECT week, count(*) AS night_orders, round(count(*) / 112.0, 1) AS per_store_night,
       round(sum(net_revenue - rider_cost - packaging_cost - store_cost), 0) AS total_cm,
       round(avg(net_revenue - rider_cost - packaging_cost - store_cost), 2) AS cm_per_order
FROM orders WHERE since_launch AND is_night GROUP BY week ORDER BY week;

-- name: day_orders_by_week_store_type  (cannibalisation check)
SELECT week, sum(n.store_id IS NOT NULL) AS night_store_day_orders, sum(n.store_id IS NULL) AS other_store_day_orders
FROM orders o LEFT JOIN night_store_cost n USING (store_id) WHERE NOT is_night GROUP BY week ORDER BY week;
