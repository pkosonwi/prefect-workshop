"""Unit tests for the CSV and SQLite load steps."""

from __future__ import annotations

import sqlite3

import pandas as pd
import pytest

from assets import _write_frames, _write_sqlite


def test_write_frames_writes_both_files(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    cust_csv = tmp_path / "clean_customers.csv"
    ord_csv = tmp_path / "clean_orders.csv"

    paths = _write_frames(orders_frame, customers_frame, str(cust_csv), str(ord_csv))

    assert paths == {"customers_csv": str(cust_csv), "orders_csv": str(ord_csv)}
    assert cust_csv.exists()
    assert ord_csv.exists()


def test_write_frames_round_trips(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    cust_csv = tmp_path / "clean_customers.csv"
    ord_csv = tmp_path / "clean_orders.csv"

    _write_frames(orders_frame, customers_frame, str(cust_csv), str(ord_csv))

    cust = pd.read_csv(cust_csv)
    ord_ = pd.read_csv(ord_csv)
    assert list(cust.columns) == list(customers_frame.columns)
    assert list(ord_.columns) == list(orders_frame.columns)
    assert len(cust) == len(customers_frame)
    assert len(ord_) == len(orders_frame)


def test_write_frames_no_index(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    cust_csv = tmp_path / "clean_customers.csv"
    ord_csv = tmp_path / "clean_orders.csv"

    _write_frames(orders_frame, customers_frame, str(cust_csv), str(ord_csv))

    with cust_csv.open() as fh:
        first_line = fh.readline().strip()
    assert first_line == "customer_id,full_name,email,phone,signup_date"


def test_write_frames_preserves_null_phone(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    cust_csv = tmp_path / "clean_customers.csv"

    _write_frames(orders_frame, customers_frame, str(cust_csv), "clean_orders.csv")

    cust = pd.read_csv(cust_csv)
    hannah = cust[cust["customer_id"] == 8]
    assert pd.isna(hannah["phone"].iloc[0])


def test_write_sqlite_creates_both_tables(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    db = tmp_path / "analytics.db"

    counts = _write_sqlite(orders_frame, customers_frame, str(db))

    assert counts == {"dim_customers": len(customers_frame), "fct_orders": len(orders_frame)}
    with sqlite3.connect(db) as conn:
        tables = {
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
    assert {"dim_customers", "fct_orders"} <= tables


def test_write_sqlite_round_trips(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    db = tmp_path / "analytics.db"

    _write_sqlite(orders_frame, customers_frame, str(db))

    with sqlite3.connect(db) as conn:
        cust = pd.read_sql_query("SELECT * FROM dim_customers", conn)
        ord_ = pd.read_sql_query("SELECT * FROM fct_orders", conn)
    assert list(cust.columns) == list(customers_frame.columns)
    assert list(ord_.columns) == list(orders_frame.columns)
    assert len(cust) == len(customers_frame)
    assert len(ord_) == len(orders_frame)


def test_write_sqlite_preserves_null_phone(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    db = tmp_path / "analytics.db"

    _write_sqlite(orders_frame, customers_frame, str(db))

    with sqlite3.connect(db) as conn:
        hannah = conn.execute(
            "SELECT phone FROM dim_customers WHERE customer_id = 8"
        ).fetchone()
    assert hannah[0] is None


def test_write_sqlite_replaces_existing_tables(
    orders_frame: pd.DataFrame, customers_frame: pd.DataFrame, tmp_path
) -> None:
    db = tmp_path / "analytics.db"

    _write_sqlite(orders_frame, customers_frame, str(db))
    subset = customers_frame.head(2)
    _write_sqlite(orders_frame, subset, str(db))

    with sqlite3.connect(db) as conn:
        n = conn.execute("SELECT COUNT(*) FROM dim_customers").fetchone()[0]
    assert n == 2
