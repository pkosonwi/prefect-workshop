"""Unit tests for the currency conversion transform."""

from __future__ import annotations

import pandas as pd
import pytest

from transforms.currency import _convert_to_usd


def test_exact_rate_match(orders_frame: pd.DataFrame, rates_frame: pd.DataFrame) -> None:
    converted, fallback_records = _convert_to_usd(orders_frame, rates_frame)

    assert converted.loc[converted["order_id"] == 102, "usd_amount"].item() == 22.00
    assert converted.loc[converted["order_id"] == 103, "usd_amount"].item() == 45.00
    assert all(r["order_id"] != 102 for r in fallback_records)


def test_explicit_usd_keeps_amount(orders_frame: pd.DataFrame, rates_frame: pd.DataFrame) -> None:
    converted, _ = _convert_to_usd(orders_frame, rates_frame)

    assert converted.loc[converted["order_id"] == 101, "usd_amount"].item() == 10.00


def test_missing_currency_assumed_usd(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame
) -> None:
    converted, _ = _convert_to_usd(orders_frame, rates_frame)

    assert converted.loc[converted["order_id"] == 104, "usd_amount"].item() == 40.00


def test_missing_rate_non_usd_falls_back_with_warning(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame
) -> None:
    with pytest.warns(UserWarning, match="105"):
        converted, fallback_records = _convert_to_usd(orders_frame, rates_frame)

    assert converted.loc[converted["order_id"] == 105, "usd_amount"].item() == 50.00
    assert [r["order_id"] for r in fallback_records] == [105]


def test_null_order_date_handled(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame
) -> None:
    orders = pd.concat(
        [
            orders_frame,
            pd.DataFrame(
                {
                    "order_id": [106],
                    "customer_id": [6],
                    "order_date": [None],
                    "total_amount": [75.5],
                    "currency": ["USD"],
                    "status": ["COMPLETED"],
                }
            ),
        ],
        ignore_index=True,
    )

    converted, _ = _convert_to_usd(orders, rates_frame)

    assert converted.loc[converted["order_id"] == 106, "usd_amount"].item() == 75.5


def test_no_rate_column_leaked(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame
) -> None:
    converted, _ = _convert_to_usd(orders_frame, rates_frame)

    assert "rate_to_usd" not in converted.columns


def test_total_usd_amount(orders_frame: pd.DataFrame, rates_frame: pd.DataFrame) -> None:
    converted, _ = _convert_to_usd(orders_frame, rates_frame)

    assert converted["usd_amount"].sum() == pytest.approx(10.0 + 22.0 + 45.0 + 40.0 + 50.0)


def test_report_records_are_only_fallback(
    orders_frame: pd.DataFrame, rates_frame: pd.DataFrame
) -> None:
    _, fallback_records = _convert_to_usd(orders_frame, rates_frame)

    assert [r["order_id"] for r in fallback_records] == [105]
    assert fallback_records[0]["usd_amount"] == 50.00
