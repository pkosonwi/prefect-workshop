"""Prefect tasks for I/O at the ETL edges (extract, load). No business logic."""

from __future__ import annotations

import sqlite3
from typing import Any

import pandas as pd
from prefect import get_run_logger, task

__all__ = ["extract_raw", "load_analytics"]


@task(name="extract-raw")
def extract_raw(source_db_path: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Read the three source views from ``shopdata.db`` into ``(customers, orders, rates)``."""
    logger = get_run_logger()

    uri = f"file:{source_db_path}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as conn:
            customers = pd.read_sql_query("SELECT * FROM vw_raw_customers", conn)
            orders = pd.read_sql_query("SELECT * FROM vw_raw_orders", conn)
            rates = pd.read_sql_query("SELECT * FROM vw_exchange_rates", conn)
    except Exception as exc:
        logger.error("extract_raw failed for %s: %s", source_db_path, exc)
        raise

    logger.info(
        "extract_raw: customers=%d rows, orders=%d rows, rates=%d rows",
        len(customers),
        len(orders),
        len(rates),
    )
    return customers, orders, rates


@task(name="load-analytics")
def load_analytics(
    fct_orders: pd.DataFrame,
    dim_customers: pd.DataFrame | None = None,
    target_db_path: str = "analytics.db",
) -> str:
    """Stub: log incoming shapes and target path without writing yet."""
    logger = get_run_logger()
    logger.info(
        "load_analytics (stub): target=%s, fct_orders=%d rows, dim_customers=%s",
        target_db_path,
        len(fct_orders),
        "n/a" if dim_customers is None else len(dim_customers),
    )
    return target_db_path