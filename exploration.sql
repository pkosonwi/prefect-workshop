-- =============================================================================
-- exploration.sql
-- Initial queries against the raw views to understand the data
-- shape, row counts, and edge cases that drive the transformation rules in
-- README.md (customers, orders, exchange rates).
-- =============================================================================


-- -----------------------------------------------------------------------------
-- Customers: row count and sample of vw_raw_customers.
-- Establishes how many customer records exist and what columns/values arrive.
-- -----------------------------------------------------------------------------
SELECT COUNT(*) FROM vw_raw_customers;
SELECT * FROM vw_raw_customers LIMIT 100;


-- -----------------------------------------------------------------------------
-- Orders: row count and sample of vw_raw_orders.
-- -----------------------------------------------------------------------------
SELECT COUNT(*) FROM vw_raw_orders;
SELECT * FROM vw_raw_orders LIMIT 100;


-- -----------------------------------------------------------------------------
-- Orders for specific customers (3 and 7).
-- Inspect order status behavior for known test customer IDs (e.g. how
-- COMPLETED vs SYSTEM_ERROR rows are distributed per customer).
-- -----------------------------------------------------------------------------
SELECT * FROM vw_raw_orders WHERE customer_id = 3;
SELECT * FROM vw_raw_orders WHERE customer_id = 7;


-- -----------------------------------------------------------------------------
-- Exchange rates: row count, sample, and distribution by currency.
-- Confirms coverage across currencies (EUR, GBP, JPY) and the date
-- range available for USD conversion.
-- -----------------------------------------------------------------------------
SELECT COUNT(*) FROM vw_exchange_rates;
SELECT * FROM vw_exchange_rates LIMIT 100;
SELECT currency, COUNT(*) FROM vw_exchange_rates GROUP BY currency;


-- -----------------------------------------------------------------------------
-- Non-USD orders with no matching exchange rate.
-- Identifies orders that fall back to the assignment rate (instead of an
-- exact-date rate) during USD conversion. These rows must be reverted after
-- the final USD conversion is applied.
--
-- Filters:
--   o.currency <> 'USD'              -- only non-USD orders need conversion
--   r.rate_to_usd IS NULL            -- no exact-date exchange rate found
--   o.status <> 'SYSTEM_ERROR'       -- exclude error rows already dropped
--   o.total_amount > 0               -- exclude non-positive amount rows
-- Ordered chronologically for easy review.
-- -----------------------------------------------------------------------------
SELECT
    o.order_id,
    o.customer_id,
    o.order_date,
    o.total_amount,
    o.currency,
    o.status
FROM vw_raw_orders AS o
LEFT JOIN vw_exchange_rates AS r
    ON r.currency = o.currency
   AND r.date = o.order_date
WHERE o.currency <> 'USD'
  AND r.rate_to_usd IS NULL
  AND o.status <> 'SYSTEM_ERROR'
  AND o.total_amount > 0
ORDER BY o.order_date, o.order_id;