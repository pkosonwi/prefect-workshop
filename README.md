# Running the pipeline

## Setup

Option A — uv (recommended):

```bash
uv sync
```

Option B — venv + requirements.txt (`requirements.txt` is generated from `uv.lock` via `uv export --format requirements.txt`):

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip3 install -r requirements.txt
```

## Run tests

```bash
.venv/bin/python -m pytest
```

Run a single test:

```bash
.venv/bin/python -m pytest tests/test_orders.py -k orphan
```

## Run the flow

```bash
.venv/bin/python -m pipeline
```

Outputs `clean_customers.csv`, `clean_orders.csv`, and `analytics.db`.

## Prefect server (optional)

Start the Prefect server to inspect flow runs and artifacts:

```bash
.venv/bin/prefect server start
```

With `PREFECT_API_URL` set, flow runs and artifacts land on the server (default UI at http://localhost:4200).

# Findings

## Customer data

### Duplicate customer IDs
Two customer IDs appear more than once in the raw source. Deduplicate records by customer ID and treat the most recent signup_date as the correct, updated record.
If two rows share the same latest signup date, keep the most recently inserted row. Also reported as materialized markdown.

### Email quality
The customer feed contains missing email values. At least one final dimension row will need the placeholder `unknown@domain.com` after deduplication, and there is no source-side validation enforcing a consistent email format. Also reported as materialized markdown. 

### Phone number format
Phone values arrive in multiple formats and should be normalized to a plain numeric string. The literal rule is to remove non-numeric characters, which means values such as `Ext 444` become `444` and `1-800-555-DINO` becomes `1800555`.

Some customer rows have missing phone numbers. The current transformation rule does not define a substitute value, so those nulls should be preserved unless a business rule is added. If no business rule exists, those null values will be reported as materialized markdown.

## Order data

### Orphaned orders
Some orders reference a customer ID that does not exist in the raw customer view, including customer ID `99`. These orders should be retained in the fact table and mapped to a dedicated unknown customer row, creating that row if it does not already exist.

### Invalid amounts
Three order rows contain non-positive include zero amounts and should be excluded from the fact table: `103`, `113`, and `114`.

### Missing order dates
At least one order has a null order date. If the currency is already USD, the order can still be retained with `usd_amount = total_amount`, but it cannot be assigned to a time period for date-based analysis. If no business rule exists, those null values will be reported as materialized markdown.

### Limited exchange-rate coverage
Exchange rates are only available for EUR, GBP, and JPY over a short date range. For non-USD orders that do not have an exact date match in the exchange-rate view, the transformation should use the assignment fallback rather than assuming those amounts are already USD, because treating them as USD would distort totals and make the conversion results less reliable.

The query below identifies the affected rows so they can be reverted after the final USD conversion is applied.

```sql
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
```

110	8	2023-05-07	89.0	EUR	COMPLETED
111	1	2023-05-08	1200.0	GBP	COMPLETED
113	9	2023-05-09	-100.0	EUR	SYSTEM_ERROR <-- Exclude due to SYSTEM_ERROR
115	3	2023-05-10	25000.0	JPY	COMPLETED
118	99	2023-05-12	500.0	GBP	COMPLETED
120	5	2023-05-14	99.99	EUR	COMPLETED

Fallback USD sum: 26888.99 USD
Converted using 2023-05-05 rates: 2530.83395 USD
Difference: 24358.15605 USD

### Order and Stock consistency
The original order transaction was not preserved before an error occurred during order cancellation. As a result, aggregate calculations such as `SUM(total_amount)` by person, week, or month may produce inaccurate values, including double counting.

