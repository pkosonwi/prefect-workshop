"""Prefect tasks for I/O at the ETL edges (extract, load). No business logic."""

from __future__ import annotations

import sqlite3

import pandas as pd
from prefect import get_run_logger, task

__all__ = ["extract_raw", "load_analytics", "load_sqlite"]


def _write_frames(
    fct_orders: pd.DataFrame,
    dim_customers: pd.DataFrame,
    customers_csv: str = "clean_customers.csv",
    orders_csv: str = "clean_orders.csv",
) -> dict[str, str]:
    """Write cleaned frames to CSV; return the written paths."""
    fct_orders.to_csv(orders_csv, index=False)
    dim_customers.to_csv(customers_csv, index=False)
    return {"customers_csv": customers_csv, "orders_csv": orders_csv}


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
    dim_customers: pd.DataFrame,
    customers_csv: str = "clean_customers.csv",
    orders_csv: str = "clean_orders.csv",
    target_db_path: str = "analytics.db",
) -> dict[str, str]:
    """Write cleaned frames to CSV; SQLite load (``target_db_path``) deferred."""
    logger = get_run_logger()
    try:
        paths = _write_frames(fct_orders, dim_customers, customers_csv, orders_csv)
    except Exception as exc:
        logger.error("load_analytics failed: %s", exc)
        raise
    logger.info(
        "load_analytics: %s (%d rows), %s (%d rows)",
        paths["customers_csv"],
        len(dim_customers),
        paths["orders_csv"],
        len(fct_orders),
    )
    return paths


def _write_sqlite(
    fct_orders: pd.DataFrame,
    dim_customers: pd.DataFrame,
    target_db_path: str = "analytics.db",
) -> dict[str, int]:
    """Write cleaned frames to SQLite tables, replacing any existing ones."""
    with sqlite3.connect(target_db_path) as conn:
        dim_customers.to_sql("dim_customers", conn, if_exists="replace", index=False)
        fct_orders.to_sql("fct_orders", conn, if_exists="replace", index=False)
    return {"dim_customers": len(dim_customers), "fct_orders": len(fct_orders)}


@task(name="load-sqlite")
def load_sqlite(
    fct_orders: pd.DataFrame,
    dim_customers: pd.DataFrame,
    target_db_path: str = "analytics.db",
) -> dict[str, int]:
    """Write cleaned frames to ``analytics.db`` (tables replaced each run)."""
    logger = get_run_logger()
    try:
        counts = _write_sqlite(fct_orders, dim_customers, target_db_path)
    except Exception as exc:
        logger.error("load_sqlite failed for %s: %s", target_db_path, exc)
        raise
    logger.info(
        "load_sqlite: %s -> dim_customers=%d, fct_orders=%d",
        target_db_path,
        counts["dim_customers"],
        counts["fct_orders"],
    )
    return counts