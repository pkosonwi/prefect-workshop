# AGENTS.md

Prefect 3.x ETL for the ShopData CLV assignment (spec: `docs/Data_Engineer_Technical_Assignment.md`).
All pure logic is testable offline; Prefect only at the edges.

## Commands
- Run tests: `.venv/bin/python -m pytest` (or `uv run pytest`). `[tool.pytest.ini_options] pythonpath = ["."]` → import modules as top-level (`assets`, `pipeline`, `transforms`).
- Single test: `.venv/bin/python -m pytest tests/test_orders.py -k orphan`
- Run the flow: `.venv/bin/python -c "from pipeline import etl_flow; etl_flow()"` or `.venv/bin/python -m pipeline`
- Prefect server: `.venv/bin/prefect server start` (port 4200; already running on this machine). Flow runs/artifacts land on it via `PREFECT_API_URL`.

## Architecture (do not restructure casually)
- `assets.py` — I/O tasks at the edges: `extract_raw` (read-only SQLite views), `load_analytics` (writes `clean_customers.csv` / `clean_orders.csv`), `load_sqlite` (writes `analytics.db` tables `dim_customers`/`fct_orders`, replaced each run).
- `transforms/` — one module per transform (`customers.py`, `order.py`); each exports a single `@task` (e.g. `clean_customers`, `clean_orders`) that is a thin wrapper. `__init__.py` is a thin re-export; keep it that way.
- `pipeline.py` — `etl_flow` = extract → clean_customers → clean_orders → load stub.

## Critical conventions
- **Never test `@task` functions directly.** They call `TableArtifact(...).create()` which writes to the API and fails outside a run context. Tests import the private pure functions (`transforms.customers._clean_customers`, `transforms.order._clean_orders`, `transforms.order._convert_to_usd`). Keep pure logic in `_`-prefixed functions.
- Artifacts are lazy in Prefect 3.8: constructing `TableArtifact(...)` does nothing; you must call `.create()`. Use `TableArtifact` (records), not `MarkdownArtifact`.
- NULLs: pandas stores `NaN` (float), never `None`, after `.map()`/merge. Guard with `pd.isna(...)`, not `is None`.
- Dedup rule: `sort_values(..., na_position="first")` then `drop_duplicates(keep="last")` → most recent `signup_date` wins; equal dates keep the last row (most recent insert). Reset index after.
- Missing exchange rate / currency → assume USD (assignment rule), and log a `WARNING` via the Prefect run logger (`get_run_logger()`) for **non-USD** fallbacks. The log lives in the `clean_orders` task body (not the pure functions, which run without a run context in tests); tests assert fallback records instead.
- Docstrings are intentionally compact (one-liners). Don't expand them.
- Commits: conventional style (`feat:`, `docs:`, `chore:`), feature branches off `master`, commit iteratively — the assignment grades commit history.

## Data gotchas (`shopdata.db`, read-only source)
- 3 views: `vw_raw_customers`, `vw_raw_orders`, `vw_exchange_rates`.
- Duplicate customers 1 & 2; NULL emails/phones; `Ext 444`/`1-800-555-DINO` phone formats.
- Non-positive orders 103/113/114 (drop). Orphan `customer_id=99` (orders 106/118) → reported but retained in fact. Order 117 has NULL `order_date` → reported as `missing_date`, retained.
- `vw_exchange_rates` only covers EUR/GBP/JPY for 2023-05-01..05-05 → 5 non-USD orders (110, 111, 115, 118, 120) have no rate and hit the assumed-USD fallback.

## Tooling
- `uv` is the package manager (`pyproject.toml` + `uv.lock`). `requirements.txt` is generated via `uv export --format requirements.txt -o requirements.txt` — do not edit it by hand.
- Source DB `shopdata.db` is committed (`.gitignore` does not exclude `*.db`); never modify it — open read-only. Generated outputs `clean_customers.csv` / `clean_orders.csv` / `analytics.db` are untracked — do not `git add` them.
- `exploration.sql` exists; `clv_report.sql` (Part 4 deliverable) is not yet created.
