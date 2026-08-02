# ShopData CLV ETL

Prefect 3.x ETL that extracts raw ShopData rows from SQLite views, cleans and
deduplicates customers, converts order amounts to USD, and loads the results to
CSV and `analytics.db` (`dim_customers` / `fct_orders`). See
[docs/Data_Engineer_Technical_Assignment.md](docs/Data_Engineer_Technical_Assignment.md)
for the full spec.

## Running the pipeline

### Setup

[uv](https://docs.astral.sh/uv/) is the only supported toolchain — it pins the
Python version (3.12 via `.python-version`) and manages the virtualenv for you.

```bash
uv sync
```

`requirements.txt` is generated from `uv.lock` via
`uv export --format requirements.txt -o requirements.txt` — don't edit it by hand.

### Commands

| Task | Command |
| --- | --- |
| Install deps | `uv sync` |
| Run all tests | `uv run pytest` |
| Run a single test | `uv run pytest tests/test_orders.py -k orphan` |
| Run the flow | `uv run pipeline.py` |
| Start Prefect server | `uv run prefect server start` |

### Run the flow

> **Note:** the Prefect server must be running **before** you run the flow —
> without it the flow fails to start (it cannot register the run or publish
> artifacts via `PREFECT_API_URL`). Start it first:

```bash
uv run prefect server start
```

Then, in a second terminal:

```bash
uv run pipeline.py
```

![Flow](docs/flow.png)

The flow wires one extract task to two cleaning transforms and two load tasks:
`extract_raw` reads the SQLite views, `clean_customers` deduplicates customers,
normalizes phone numbers, and fills missing emails, `clean_orders` drops
non-positive orders and converts amounts to USD, then `load_analytics` writes
the CSVs and `load_sqlite` writes `dim_customers` / `fct_orders`.

Outputs `clean_customers.csv`, `clean_orders.csv`, and `analytics.db`
(`dim_customers` / `fct_orders` tables, replaced each run).

### Report artifacts

The flow also publishes four report artifacts as materialized markdown tables,
visible on the Prefect server under the flow run's Artifacts tab:

- `customer-dedup-report` — duplicate customer records discarded during deduplication
- `customer-quality-report` — customers with missing email, missing phone, or invalid phone
- `order-conversion-report` — non-USD orders without a matching exchange rate (treated as USD per the assignment business rule)
- `order-filter-report` — orders dropped, orphaned, missing an order date, or with a missing currency resolved to USD

![Artifacts](docs/artifacts.png)

### Prefect server

The Prefect server must be running before the flow starts — flow runs and report
artifacts land on it via `PREFECT_API_URL` (default UI at http://localhost:4200).

```bash
uv run prefect server start
```

# Findings

## Customer data

### Duplicate customer IDs
Two customer IDs (1 and 2) appear more than once in the raw source. Records are
deduplicated by customer ID with the most recent `signup_date` kept as the
correct, updated record; equal dates keep the most recently inserted row.
Discarded duplicates are listed in `customer-dedup-report`.

![Customer dedup report](docs/customer-dedupe-report.png)

### Email quality
The customer feed contains missing email values. Missing emails are filled with
the placeholder `unknown@domain.com` after deduplication; there is no
source-side validation enforcing a consistent email format. Affected rows are
listed in `customer-quality-report`.

### Phone number format
Phone values arrive in multiple formats and are normalized to a plain numeric
string by removing non-numeric characters: `Ext 444` becomes `444` and
`1-800-555-DINO` becomes `1800555`.

Some customer rows have missing phone numbers. The cleaning rule does not
define a substitute value, so those nulls are preserved as-is and reported in
`customer-quality-report`.

![Customer quality report](docs/customer-quality-report.png)

## Order data

### Orphaned orders
Orders 106 and 118 reference customer ID `99`, which does not exist in the raw
customer view. They are retained in the fact table and mapped to a dedicated
unknown customer row, created if it does not already exist. They are flagged as
`orphaned` in `order-filter-report`.

### Invalid amounts
Three order rows contain non-positive (including zero) amounts and are
excluded from the fact table: `103`, `113`, and `114`. They are flagged as
`non_positive` in `order-filter-report`.

![Order filter report](docs/order-filter-report.png)

### Missing order dates
Order 117 has a null order date. Since its currency is USD, it is retained with
`usd_amount = total_amount`, but it cannot be assigned to a time period for
date-based analysis. It is flagged as `missing_date` in `order-filter-report`.

### Limited exchange-rate coverage
Exchange rates are only available for EUR, GBP, and JPY over a short date
range. For non-USD orders that do not have an exact date match in the
exchange-rate view, the assignment business rule is to treat the amount as
already USD. The pipeline applies that rule — it does not assume anything on
its own — logs a `WARNING` for the affected orders on each run, and reports
every affected row in `order-conversion-report` so the distortion stays
visible.

The query below identifies the affected rows so they can be reverted after the
final USD conversion is applied.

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

| order_id | customer_id | order_date | total_amount | currency | status |
| --- | --- | --- | --- | --- | --- |
| 110 | 8 | 2023-05-07 | 89.0 | EUR | COMPLETED |
| 111 | 1 | 2023-05-08 | 1200.0 | GBP | COMPLETED |
| 113 | 9 | 2023-05-09 | -100.0 | EUR | SYSTEM_ERROR |
| 115 | 3 | 2023-05-10 | 25000.0 | JPY | COMPLETED |
| 118 | 99 | 2023-05-12 | 500.0 | GBP | COMPLETED |
| 120 | 5 | 2023-05-14 | 99.99 | EUR | COMPLETED |

Row 113 is listed for reference only: it is excluded from the analysis by the
`SYSTEM_ERROR` status (and its non-positive amount). The fallback sum below
covers the five retained orders.

```
Fallback USD sum: 26888.99 USD
Converted using 2023-05-05 rates: 2530.83395 USD
Difference: 24358.15605 USD
```

![Order conversion report](docs/order-conversion-report.png)

### Order and stock consistency
The original order transaction was not preserved before an error occurred
during order cancellation. As a result, aggregate calculations such as
`SUM(total_amount)` by person, week, or month may produce inaccurate values,
including double counting.
