"""Unit tests for the order cleaning transform."""

from __future__ import annotations

import pandas as pd
import pytest

from transforms.order import _clean_orders


def test_exact_rate_match(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, fallback, _ = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned.loc[cleaned["order_id"] == 102, "usd_amount"].item() == 22.00
    assert cleaned.loc[cleaned["order_id"] == 103, "usd_amount"].item() == 45.00
    assert all(r["order_id"] != 102 for r in fallback)


def test_explicit_usd_keeps_amount(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, _ = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned.loc[cleaned["order_id"] == 101, "usd_amount"].item() == 10.00


def test_missing_currency_assumed_usd(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, _ = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned.loc[cleaned["order_id"] == 104, "usd_amount"].item() == 40.00


def test_missing_currency_filled_to_usd(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, problems = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned.loc[cleaned["order_id"] == 104, "currency"].item() == "USD"
    missing = [r for r in problems if r["issue"] == "missing_currency"]
    assert [r["order_id"] for r in missing] == [104]
    assert missing[0]["currency_resolved"] == "USD"


def test_missing_rate_non_usd_falls_back_with_warning(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    with pytest.warns(UserWarning, match="105"):
        cleaned, fallback, _ = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned.loc[cleaned["order_id"] == 105, "usd_amount"].item() == 50.00
    assert [r["order_id"] for r in fallback] == [105, 107]


def test_null_order_date_handled(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, _ = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned.loc[cleaned["order_id"] == 108, "usd_amount"].item() == 60.0


def test_non_positive_orders_dropped(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, problems = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned["order_id"].tolist() == [101, 102, 103, 104, 105, 107, 108]
    dropped = [r for r in problems if r["issue"] == "non_positive"]
    assert [r["order_id"] for r in dropped] == [106]


def test_orphan_orders_retained_but_reported(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, problems = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert 107 in cleaned["order_id"].tolist()
    orphaned = [r for r in problems if r["issue"] == "orphaned"]
    assert [r["order_id"] for r in orphaned] == [107]


def test_missing_order_date_reported(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, problems = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert 108 in cleaned["order_id"].tolist()
    missing = [r for r in problems if r["issue"] == "missing_date"]
    assert [r["order_id"] for r in missing] == [108]


def test_no_rate_column_leaked(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, _ = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert "rate_to_usd" not in cleaned.columns


def test_total_usd_amount(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    cleaned, _, _ = _clean_orders(orders_frame, rates_frame, customers_frame)

    assert cleaned["usd_amount"].sum() == pytest.approx(
        10.0 + 22.0 + 45.0 + 40.0 + 50.0 + 100.0 + 60.0
    )


def test_missing_columns_raise(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame, customers_frame: pd.DataFrame
) -> None:
    with pytest.raises(ValueError, match="currency"):
        _clean_orders(orders_frame.drop(columns=["currency"]), rates_frame, customers_frame)
