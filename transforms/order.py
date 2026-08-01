"""Order cleaning transform.

Drop orders with ``total_amount <= 0`` (system errors), then convert amounts to
USD as ``usd_amount`` using the daily exchange-rate view. Missing currency or
missing exchange rate -> assumed USD per the assignment.
"""

from __future__ import annotations

import warnings

import pandas as pd
from prefect import task
from prefect.artifacts import TableArtifact

__all__ = ["clean_orders"]

_ARTIFACT_CONVERSION_KEY = "order-conversion-report"
_ARTIFACT_FILTER_KEY = "order-filter-report"
_FALLBACK_COLUMNS = [
    "order_id",
    "customer_id",
    "order_date",
    "total_amount",
    "currency",
    "usd_amount",
]
_PROBLEM_COLUMNS = [
    "order_id",
    "customer_id",
    "order_date",
    "total_amount",
    "currency",
    "status",
    "issue",
]
_REQUIRED_COLUMNS = ["order_id", "customer_id", "order_date", "total_amount", "currency"]


def _convert_to_usd(
    orders: pd.DataFrame, rates: pd.DataFrame
) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    """Convert ``orders`` to USD; return ``(orders_with_usd, fallback_records)``."""
    merged = orders.merge(
        rates.rename(columns={"date": "order_date"}),
        how="left",
        on=["currency", "order_date"],
    )
    fallback = merged["rate_to_usd"].isna() & merged["currency"].notna() & (
        merged["currency"] != "USD"
    )

    if fallback_ids := sorted(merged.loc[fallback, "order_id"]):
        warnings.warn(
            "Non-USD orders without a matching exchange rate assumed to be USD: "
            + ", ".join(map(str, fallback_ids)),
            UserWarning,
            stacklevel=2,
        )

    merged["usd_amount"] = (merged["total_amount"] * merged["rate_to_usd"].fillna(1.0)).round(2)
    return merged.drop(columns=["rate_to_usd"]), merged.loc[fallback, _FALLBACK_COLUMNS].to_dict(
        "records"
    )


def _clean_orders(
    orders: pd.DataFrame, rates: pd.DataFrame, customers: pd.DataFrame
) -> tuple[pd.DataFrame, list[dict[str, object]], list[dict[str, object]]]:
    """Pure cleaning: return ``(orders_clean, fallback_records, problem_records)``."""
    missing = [c for c in _REQUIRED_COLUMNS if c not in orders.columns]
    if missing:
        raise ValueError(f"orders missing columns: {missing}")

    non_positive = orders["total_amount"] <= 0
    existing_ids = set(customers["customer_id"])
    orphaned = ~orders["customer_id"].isin(existing_ids)
    missing_date = orders["order_date"].fillna("").astype(str).str.strip().eq("")
    missing_currency = orders["currency"].isna()

    problem_records = _build_problem_records(
        orders, non_positive, orphaned, missing_date, missing_currency
    )

    orders = orders.copy()
    orders["currency"] = orders["currency"].fillna("USD")
    result, fallback_records = _convert_to_usd(orders.loc[~non_positive], rates)
    return result.reset_index(drop=True), fallback_records, problem_records


def _build_problem_records(
    orders: pd.DataFrame,
    non_positive: pd.Series,
    orphaned: pd.Series,
    missing_date: pd.Series,
    missing_currency: pd.Series,
) -> list[dict[str, object]]:
    """One record per issue: ``non_positive``, ``orphaned``, ``missing_date``, ``missing_currency``."""
    records: list[dict[str, object]] = []
    for issue, mask in (
        ("non_positive", non_positive),
        ("orphaned", orphaned),
        ("missing_date", missing_date),
        ("missing_currency", missing_currency),
    ):
        for _, row in orders.loc[mask].iterrows():
            record = {
                "order_id": row["order_id"],
                "customer_id": row["customer_id"],
                "order_date": row["order_date"],
                "total_amount": row["total_amount"],
                "currency": row["currency"],
                "status": row["status"],
                "issue": issue,
            }
            if issue == "missing_currency":
                record["currency_resolved"] = "USD"
            records.append(record)
    return records


@task(name="clean-orders")
def clean_orders(
    orders: pd.DataFrame, rates: pd.DataFrame, customers: pd.DataFrame
) -> pd.DataFrame:
    """Drop non-positive orders, convert the rest to USD, and report problems."""
    result, fallback_records, problem_records = _clean_orders(orders, rates, customers)
    TableArtifact(
        key=_ARTIFACT_CONVERSION_KEY,
        description="Non-USD orders without a matching exchange rate (assumed USD)",
        table=fallback_records,
    ).create()
    TableArtifact(
        key=_ARTIFACT_FILTER_KEY,
        description="Orders dropped, orphaned, missing an order date, or with currency assumed USD",
        table=problem_records,
    ).create()
    return result
