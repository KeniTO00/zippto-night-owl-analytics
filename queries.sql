-- Assumes cleaned_orders has one delivered original order per order_id and
-- refund_gmv is a parent-linked refund aggregate. Timestamps already normalized to IST.

-- Q1: cleaned delivered orders, all 16 weeks
SELECT COUNT(*) AS delivered_orders FROM cleaned_orders;

-- Q2: net GMV (GMV less refunds) by city since launch, ranked
SELECT city, SUM(gmv - refund_gmv) AS net_gmv
FROM cleaned_orders WHERE since_launch = TRUE
GROUP BY city ORDER BY net_gmv DESC;

-- Q3: night share since launch; Night is 00:00–03:59 IST
SELECT 100.0 * SUM(CASE WHEN hour_ist BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*) AS night_share_pct
FROM cleaned_orders WHERE since_launch = TRUE;

-- Q4: order-level GMV AOV by Night/Day
SELECT hour_band, AVG(gmv) AS aov
FROM cleaned_orders WHERE since_launch = TRUE GROUP BY hour_band;

-- Q5: delivered within promised_minutes
SELECT hour_band, 100.0 * AVG(CAST(on_time AS INTEGER)) AS on_time_pct
FROM cleaned_orders WHERE since_launch = TRUE GROUP BY hour_band;

-- Q6: contribution margin. First build full eligible_store x launch_night_date spine,
-- charge ₹2,300 per store-night (including zero-order nights), then allocate night total
-- across night orders. For Day, store-night cost is zero.
WITH order_variable_cm AS (
  SELECT hour_band, SUM(0.22*(gmv-refund_gmv-discount)+delivery_fee-rider_cost-7) AS variable_cm,
         COUNT(*) AS n_orders
  FROM cleaned_orders WHERE since_launch = TRUE GROUP BY hour_band
), store_fixed AS (
  SELECT SUM(store_night_cost) AS night_fixed_cost FROM store_night_spine
)
SELECT o.hour_band,
       (o.variable_cm - CASE WHEN o.hour_band='Night' THEN s.night_fixed_cost ELSE 0 END)/o.n_orders AS cm_per_order
FROM order_variable_cm o CROSS JOIN store_fixed s;

-- Q7: city with most negative Night CM/order; store_night_spine contains 4 night-enabled
-- stores per city x 56 launch dates and therefore includes zero-order store-nights.
WITH city_variable AS (
  SELECT city, COUNT(*) AS n_orders,
         SUM(0.22*(gmv-refund_gmv-discount)+delivery_fee-rider_cost-7) AS variable_cm
  FROM cleaned_orders WHERE since_launch=TRUE AND hour_band='Night' GROUP BY city
), city_fixed AS (
  SELECT city, SUM(store_night_cost) AS fixed_cost FROM store_night_spine GROUP BY city
)
SELECT v.city, (v.variable_cm-f.fixed_cost)/v.n_orders AS cm_per_night_order
FROM city_variable v JOIN city_fixed f USING(city)
ORDER BY cm_per_night_order ASC LIMIT 1;

-- Q8: repeat rate among customers with >=1 Night order
WITH night_customer_orders AS (
  SELECT customer_id, COUNT(*) AS n
  FROM cleaned_orders WHERE since_launch=TRUE AND hour_band='Night' GROUP BY customer_id
)
SELECT 100.0*AVG(CASE WHEN n>=2 THEN 1.0 ELSE 0.0 END) AS repeat_rate_pct
FROM night_customer_orders;

-- Q9: refund GMV / original GMV by band
SELECT hour_band, 100.0*SUM(refund_gmv)/SUM(gmv) AS refund_rate_pct
FROM cleaned_orders WHERE since_launch=TRUE GROUP BY hour_band;

-- Q10: exact duplicate source rows removed. Run against raw table before cleaning.
SELECT COUNT(*) FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY all_source_columns ORDER BY source_row_number) AS rn
  FROM raw_orders
) d WHERE rn>1;

-- Q11: raw explicit UTC timestamps, counted before normalization
SELECT COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12: assigned-user denominator includes customers with zero orders
WITH assigned AS (
  SELECT customer_id, experiment_group FROM experiment_assignment
), per_user AS (
  SELECT a.customer_id, a.experiment_group,
         SUM(CASE WHEN o.since_launch=TRUE AND o.hour_band='Night' THEN 1 ELSE 0 END) AS night_orders
  FROM assigned a LEFT JOIN cleaned_orders o USING(customer_id)
  GROUP BY a.customer_id, a.experiment_group
)
SELECT experiment_group, AVG(1.0*night_orders) AS night_orders_per_assigned_user
FROM per_user GROUP BY experiment_group;
