"""Shared dummy-frame fixtures so tests stay independent of any live database."""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def orders_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": [101, 102, 103, 104, 105],
            "customer_id": [1, 2, 3, 4, 5],
            "order_date": [
                "2023-05-01",
                "2023-05-02",
                "2023-05-03",
                "2023-05-04",
                "2023-05-05",
            ],
            "total_amount": [10.0, 20.0, 30.0, 40.0, 50.0],
            "currency": ["USD", "EUR", "GBP", None, "JPY"],
            "status": ["COMPLETED"] * 5,
        }
    )


@pytest.fixture
def rates_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "currency": ["EUR", "EUR", "GBP"],
            "date": ["2023-05-02", "2023-05-10", "2023-05-03"],
            "rate_to_usd": [1.1, 1.2, 1.5],
        }
    )
