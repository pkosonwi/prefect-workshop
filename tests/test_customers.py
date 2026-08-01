"""Unit tests for the customer cleaning transform."""

from __future__ import annotations

import pandas as pd
import pytest

from transforms.customers import _clean_customers, _standardize_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+1 (555) 123-4567", "15551234567"),
        ("555-987-6543", "5559876543"),
        ("Ext 444", "444"),
        ("1-800-555-DINO", "1800555"),
        ("(555) 333 4444", "5553334444"),
        (None, None),
        ("", None),
        ("   ", None),
    ],
)
def test_standardize_phone(raw: str | None, expected: str | None) -> None:
    assert _standardize_phone(raw) == expected


def test_dedup_keeps_most_recent_signup_date(customers_frame: pd.DataFrame) -> None:
    cleaned, dropped, _ = _clean_customers(customers_frame)

    assert len(cleaned) == 8
    by_id = cleaned.set_index("customer_id")
    assert by_id.loc[1, "email"] == "alice.smith@example.com"
    assert by_id.loc[2, "email"] == "bob.jones@example.com"
    assert [r["customer_id"] for r in dropped] == [1, 2]


def test_dedup_tie_break_keeps_last_row(customers_frame: pd.DataFrame) -> None:
    tie = pd.DataFrame(
        {
            "customer_id": [9, 9],
            "full_name": ["Same", "Same"],
            "email": ["first@example.com", "second@example.com"],
            "phone": ["1112223333", "1112223333"],
            "signup_date": ["2023-01-01", "2023-01-01"],
        }
    )

    cleaned, _, _ = _clean_customers(tie)

    assert cleaned.loc[0, "email"] == "second@example.com"


def test_email_filled_only_when_unresolvable(customers_frame: pd.DataFrame) -> None:
    cleaned, _, _ = _clean_customers(customers_frame)
    by_id = cleaned.set_index("customer_id")

    assert by_id.loc[8, "email"] == "unknown@domain.com"
    assert (cleaned["email"] == "unknown@domain.com").sum() == 1


def test_phones_standardized(customers_frame: pd.DataFrame) -> None:
    cleaned, _, _ = _clean_customers(customers_frame)
    by_id = cleaned.set_index("customer_id")

    assert by_id.loc[1, "phone"] == "15551234567"
    assert by_id.loc[4, "phone"] == "444"
    assert by_id.loc[7, "phone"] == "5553334444"


def test_null_phones_preserved(customers_frame: pd.DataFrame) -> None:
    cleaned, _, _ = _clean_customers(customers_frame)
    by_id = cleaned.set_index("customer_id")

    assert pd.isna(by_id.loc[5, "phone"])
    assert pd.isna(by_id.loc[8, "phone"])


def test_missing_columns_raise(customers_frame: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="signup_date"):
        _clean_customers(customers_frame.drop(columns=["signup_date"]))


def test_quality_records(customers_frame: pd.DataFrame) -> None:
    _, _, quality = _clean_customers(customers_frame)
    by_customer = {}
    for r in quality:
        by_customer.setdefault(r["customer_id"], []).append(r["issue"])

    assert by_customer[4] == ["invalid_phone"]
    assert by_customer[5] == ["missing_phone"]
    assert set(by_customer[8]) == {"missing_email", "missing_phone"}
    assert sorted(by_customer) == [4, 5, 8]

    invalid = next(r for r in quality if r["issue"] == "invalid_phone")
    assert invalid["phone"] == "Ext 444"
    assert invalid["parsed_phone"] == "444"
