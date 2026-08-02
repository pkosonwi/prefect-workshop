"""Unit tests for the CSV and SQLite load steps."""

from __future__ import annotations

import sqlite3

import pandas as pd
import pytest

from assets import _write_frames, _write_sqlite


def test_write_frames(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    cust_csv = tmp_path / "clean_customers.csv"
    ord_csv = tmp_path / "clean_orders.csv"

    paths = _write_frames(orders_frame, customers_frame, str(cust_csv), str(ord_csv))

    assert paths == {"customers_csv": str(cust_csv), "orders_csv": str(ord_csv)}
    cust = pd.read_csv(cust_csv)
    ord_ = pd.read_csv(ord_csv)
    assert set(cust.columns) == set(customers_frame.columns)
    assert set(ord_.columns) == set(orders_frame.columns)
    assert len(cust) == len(customers_frame)
    assert len(ord_) == len(orders_frame)
    with cust_csv.open() as fh:
        assert fh.readline().strip() == "customer_id,full_name,email,phone,signup_date"
    hannah = cust[cust["customer_id"] == 8]
    assert pd.isna(hannah["phone"].iloc[0])


def test_write_sqlite(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    db = tmp_path / "analytics.db"

    counts = _write_sqlite(orders_frame, customers_frame, str(db))

    assert counts == {"dim_customers": len(customers_frame), "fct_orders": len(orders_frame)}
    with sqlite3.connect(db) as conn:
        tables = {
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        cust = pd.read_sql_query("SELECT * FROM dim_customers", conn)
        ord_ = pd.read_sql_query("SELECT * FROM fct_orders", conn)
        hannah = conn.execute(
            "SELECT phone FROM dim_customers WHERE customer_id = 8"
        ).fetchone()
    assert {"dim_customers", "fct_orders"} <= tables
    assert set(cust.columns) == set(customers_frame.columns)
    assert set(ord_.columns) == set(orders_frame.columns)
    assert len(cust) == len(customers_frame)
    assert len(ord_) == len(orders_frame)
    assert hannah[0] is None

    subset = customers_frame.head(2)
    _write_sqlite(orders_frame, subset, str(db))
    with sqlite3.connect(db) as conn:
        n = conn.execute("SELECT COUNT(*) FROM dim_customers").fetchone()[0]
    assert n == 2
