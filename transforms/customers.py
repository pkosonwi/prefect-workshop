"""Customer cleaning transform.

Deduplicate by ``customer_id`` (most recent ``signup_date`` wins), standardize
``phone`` to digits only, and fill missing emails with ``unknown@domain.com``.
"""

from __future__ import annotations

import re

import pandas as pd
from prefect import task
from prefect.artifacts import TableArtifact

__all__ = ["clean_customers"]

_EMAIL_FALLBACK = "unknown@domain.com"
# Simplified programmatic implementation of ITU-T Recommendation E.164 (the
# international standard for public telecommunication numbering plans):
# a look valid phone is 7-15 digits with a non-zero leading digit.
# We use this to flag phones that parse to fewer digits or start with 0 as look invalid.
_PHONE_RE = re.compile(r"^[1-9]\d{6,14}$")
_REQUIRED_COLUMNS = ["customer_id", "full_name", "email", "phone", "signup_date"]


def _standardize_phone(value: str | None) -> str | None:
    """Keep digits only; ``None``/blank -> ``None``."""
    if pd.isna(value):
        return None
    digits = re.sub(r"\D", "", value)
    return digits or None


def _clean_customers(
    customers: pd.DataFrame,
) -> tuple[pd.DataFrame, list[dict[str, object]], list[dict[str, object]]]:
    """Pure cleaning: return ``(customers_clean, dropped_records, quality_records)``."""
    missing = [c for c in _REQUIRED_COLUMNS if c not in customers.columns]
    if missing:
        raise ValueError(f"customers missing columns: {missing}")

    ordered = customers.sort_values("signup_date", na_position="first", kind="stable")
    cleaned = ordered.drop_duplicates("customer_id", keep="last")
    dropped = ordered.loc[~ordered.index.isin(cleaned.index)]
    dropped_records = dropped.to_dict("records")

    quality_records = _build_quality_records(cleaned)

    cleaned = cleaned.reset_index(drop=True)
    cleaned["phone"] = cleaned["phone"].map(_standardize_phone)
    cleaned["email"] = cleaned["email"].replace(r"^\s*$", _EMAIL_FALLBACK, regex=True).fillna(
        _EMAIL_FALLBACK
    )
    return cleaned, dropped_records, quality_records


def _is_missing_email(email: object) -> bool:
    return pd.isna(email) or (isinstance(email, str) and not email.strip())


def _build_quality_records(customers: pd.DataFrame) -> list[dict[str, object]]:
    """One record per issue: missing email, missing phone, or invalid phone."""
    records: list[dict[str, object]] = []
    for _, row in customers.iterrows():
        parsed = _standardize_phone(row["phone"])
        if _is_missing_email(row["email"]):
            records.append(
                {
                    "customer_id": row["customer_id"],
                    "full_name": row["full_name"],
                    "email": row["email"],
                    "phone": row["phone"],
                    "parsed_phone": parsed,
                    "issue": "missing_email",
                }
            )
        if parsed is None:
            issue = "missing_phone"
        elif not _PHONE_RE.match(parsed):
            issue = "invalid_phone"
        else:
            continue
        records.append(
            {
                "customer_id": row["customer_id"],
                "full_name": row["full_name"],
                "email": row["email"],
                "phone": row["phone"],
                "parsed_phone": parsed,
                "issue": issue,
            }
        )
    return records


@task(name="clean-customers")
def clean_customers(customers: pd.DataFrame) -> pd.DataFrame:
    """Deduplicate, standardize phone, and fill missing emails."""
    cleaned, dropped_records, quality_records = _clean_customers(customers)
    TableArtifact(
        key="customer-dedup-report",
        description="Duplicate customer records discarded during deduplication",
        table=dropped_records,
    ).create()
    TableArtifact(
        key="customer-quality-report",
        description="Customers with missing email, missing phone, or invalid phone",
        table=quality_records,
    ).create()
    return cleaned
