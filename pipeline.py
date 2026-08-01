"""ETL orchestration: wire :mod:`assets` I/O tasks with :mod:`transforms`."""

from __future__ import annotations

import pandas as pd
from prefect import flow, get_run_logger

from assets import extract_raw, load_analytics, load_sqlite
from transforms import clean_customers, clean_orders


@flow(name="shopdata-etl")
def etl_flow(source_db_path: str = "shopdata.db") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extract -> clean customers -> clean orders to USD -> load CSV + SQLite."""
    logger = get_run_logger()
    logger.info("etl_flow starting: source=%s", source_db_path)

    customers, orders, rates = extract_raw(source_db_path)
    dim_customers = clean_customers(customers)
    fct_orders = clean_orders(orders, rates, dim_customers)
    load_analytics(fct_orders, dim_customers=dim_customers)
    load_sqlite(fct_orders, dim_customers=dim_customers)

    logger.info(
        "etl_flow finished: customers=%d, orders=%d",
        len(dim_customers),
        len(fct_orders),
    )
    return dim_customers, fct_orders


if __name__ == "__main__":
    etl_flow()