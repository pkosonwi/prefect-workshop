"""Unit tests for the order cleaning transform."""

from __future__ import annotations

import pandas as pd
import pytest

from transforms.order import _clean_orders


def test_usd_conversion(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, fallback, _ = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned.loc[cleaned["order_id"] == 102, "usd_amount"].item() == 22.00
    assert cleaned.loc[cleaned["order_id"] == 103, "usd_amount"].item() == 45.00
    assert cleaned.loc[cleaned["order_id"] == 101, "usd_amount"].item() == 10.00
    assert cleaned.loc[cleaned["order_id"] == 104, "usd_amount"].item() == 40.00
    assert cleaned.loc[cleaned["order_id"] == 105, "usd_amount"].item() == 50.00
    assert cleaned.loc[cleaned["order_id"] == 107, "usd_amount"].item() == 100.00
    assert cleaned.loc[cleaned["order_id"] == 108, "usd_amount"].item() == 60.00
    assert cleaned["usd_amount"].sum() == pytest.approx(327.00)
    assert {r["order_id"] for r in fallback} == {105, 107}
    assert "rate_to_usd" not in cleaned.columns


def test_drops_and_retains(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, problems = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert set(cleaned["order_id"]) == {101, 102, 103, 104, 105, 107, 108}
    dropped = [r for r in problems if r["issue"] == "non_positive"]
    assert {r["order_id"] for r in dropped} == {106, 109}

    assert 107 in cleaned["order_id"].tolist()
    orphaned = [r for r in problems if r["issue"] == "orphaned"]
    assert [r["order_id"] for r in orphaned] == [107]

    assert 108 in cleaned["order_id"].tolist()
    missing = [r for r in problems if r["issue"] == "missing_date"]
    assert [r["order_id"] for r in missing] == [108]


def test_currency_problems(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, problems = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned.loc[cleaned["order_id"] == 104, "currency"].item() == "USD"
    missing = [r for r in problems if r["issue"] == "missing_currency"]
    assert [r["order_id"] for r in missing] == [104]
    assert missing[0]["currency_resolved"] == "USD"


def test_missing_columns_raise(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    with pytest.raises(ValueError, match="currency"):
        _clean_orders(orders_frame.drop(columns=["currency"]), rates_frame, customers_frame)
