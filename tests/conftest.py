"""Shared dummy-frame fixtures so tests stay independent of any live database."""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def orders_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": [101, 102, 103, 104, 105, 106, 107, 108, 109],
            "customer_id": [1, 2, 3, 4, 5, 3, 99, 6, 2],
            "order_date": [
                "2023-05-01",
                "2023-05-02",
                "2023-05-03",
                "2023-05-04",
                "2023-05-05",
                "2023-05-06",
                "2023-05-09",
                None,
                "2023-05-07",
            ],
            "total_amount": [10.0, 20.0, 30.0, 40.0, 50.0, -50.0, 100.0, 60.0, 0.0],
            "currency": ["USD", "EUR", "GBP", None, "JPY", "USD", "EUR", "USD", "USD"],
            "status": ["COMPLETED"] * 9,
        }
    )


@pytest.fixture
def customers_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "customer_id": [1, 1, 2, 2, 3, 4, 5, 6, 7, 8, 11],
            "full_name": [
                "Alice Smith",
                "Alice Smith",
                "Bob Jones",
                "Bob Jones",
                "Charlie Brown",
                "Diana Prince",
                "Evan Wright",
                "Fiona Gallagher",
                "George Costanza",
                "Hannah Abbott",
                "Iris West",
            ],
            "email": [
                "alice@example.com",
                "alice.smith@example.com",
                None,
                "bob.jones@example.com",
                "charlie.b@example.com",
                "diana@example.com",
                "evan@example.com",
                "fiona@example.com",
                "george@vandelay.com",
                None,
                "   ",
            ],
            "phone": [
                "+1 (555) 123-4567",
                "15551234567",
                "555-987-6543",
                "555-987-6543",
                "1234567890",
                "Ext 444",
                None,
                "555-111-2222",
                "(555) 333 4444",
                None,
                "555-0000",
            ],
            "signup_date": [
                "2023-01-15",
                "2023-06-01",
                "2023-02-20",
                "2023-09-15",
                "2023-03-05",
                "2023-04-10",
                "2023-04-15",
                "2023-05-12",
                "2023-06-15",
                "2023-07-01",
                "2023-07-15",
            ],
        }
    )


@pytest.fixture
def rates_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "currency": ["JPY", "EUR", "GBP"],
            "date": ["2023-05-02", "2023-05-02", "2023-05-03"],
            "rate_to_usd": [0.0069, 1.1, 1.5],
        }
    )
