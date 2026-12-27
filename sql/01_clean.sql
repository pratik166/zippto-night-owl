-- Input tables: raw_orders, stores, customers, experiment_assignment, rider_cost, cost_sheet (SQLite)

-- 1. Normalise every raw row: IST timestamps, canonical city, refund parent key
DROP TABLE IF EXISTS norm;
CREATE TABLE norm AS
SELECT order_id,
       CASE WHEN status = 'REFUNDED' THEN replace(order_id, '-R', '') ELSE order_id END AS parent_id,
       customer_id, store_id, rider_id,
       CASE lower(trim(city))
            WHEN 'bombay' THEN 'Mumbai'      WHEN 'mumbai' THEN 'Mumbai'
            WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'gurgaon' THEN 'Gurugram'   WHEN 'gurugram' THEN 'Gurugram'
            WHEN 'hyd' THEN 'Hyderabad'      WHEN 'hyderabad' THEN 'Hyderabad'
       END AS city,
       CASE WHEN created_at LIKE '%Z'
            THEN datetime(replace(replace(created_at, 'T', ' '), 'Z', ''), '+330 minutes')
            ELSE created_at END AS ist,
       status, gmv, discount, delivery_fee, promo_code, promised_minutes, delivered_minutes,
       upper(is_test) = 'TRUE' AS is_test
FROM raw_orders;

-- 2. One row per order_id (duplicates agree on every field once normalised)
DROP TABLE IF EXISTS dedup;
CREATE TABLE dedup AS
SELECT * FROM (SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY ist) AS rn FROM norm)
WHERE rn = 1;

-- 3. Delivered, non-test orders with their refunds and costs
DROP TABLE IF EXISTS refunds;
CREATE TABLE refunds AS
SELECT parent_id, -sum(gmv) AS refund FROM dedup WHERE status = 'REFUNDED' AND NOT is_test GROUP BY parent_id;
CREATE INDEX ix_ref ON refunds(parent_id);

DROP TABLE IF EXISTS orders;
CREATE TABLE orders AS
WITH base AS (
  SELECT d.order_id, d.customer_id, d.store_id, d.city, d.ist, d.gmv, d.discount, d.delivery_fee,
         d.promo_code, d.promised_minutes, d.delivered_minutes,
         CAST(strftime('%H', d.ist) AS INTEGER) AS hour,
         date(d.ist) AS order_date,
         CAST((julianday(date(d.ist)) - julianday('2026-08-03')) / 7 AS INTEGER) + 1 AS week,
         d.ist >= '2026-09-28 00:00:00' AS since_launch,
         coalesce(r.refund, 0) AS refund
  FROM dedup d LEFT JOIN refunds r ON r.parent_id = d.order_id
  WHERE d.status = 'DELIVERED' AND NOT d.is_test
),
night_load AS (   -- orders per store-night, to spread the night store cost
  SELECT store_id, order_date, count(*) AS n FROM base WHERE hour < 4 AND since_launch GROUP BY 1, 2
)
SELECT b.*,
       b.hour < 4 AS is_night,
       a.experiment_group,
       c.margin * (b.gmv - b.discount) + b.delivery_fee AS net_revenue,
       rc.rider_cost_per_order AS rider_cost,
       c.packaging AS packaging_cost,
       CASE WHEN b.hour < 4 AND b.since_launch THEN c.night_store_cost / nl.n ELSE 0 END AS store_cost,
       b.delivered_minutes <= b.promised_minutes AS on_time
FROM base b
CROSS JOIN cost_sheet c
JOIN rider_cost rc ON rc.hour = b.hour
LEFT JOIN experiment_assignment a ON a.customer_id = b.customer_id
LEFT JOIN night_load nl ON nl.store_id = b.store_id AND nl.order_date = b.order_date;

-- 4. Night store cost by store, including store-nights with no orders
DROP TABLE IF EXISTS night_store_cost;
CREATE TABLE night_store_cost AS
WITH nights AS (SELECT count(DISTINCT order_date) AS n FROM orders WHERE since_launch)
SELECT s.store_id, s.city, nights.n AS nights, nights.n * c.night_store_cost AS cost
FROM stores s CROSS JOIN nights CROSS JOIN cost_sheet c
WHERE upper(s.night_enabled) = 'TRUE';
