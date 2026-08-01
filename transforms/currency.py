"""Convert order amounts to USD.

Missing currency or exchange-rate -> assumed USD per the assignment. Publishes a
``currency-conversion-report`` Table artifact of the non-USD fallback orders.
"""

from __future__ import annotations

import warnings

import pandas as pd
from prefect import task
from prefect.artifacts import TableArtifact

__all__ = ["convert_orders"]

_ARTIFACT_KEY = "currency-conversion-report"
_REPORT_COLUMNS = [
    "order_id",
    "customer_id",
    "order_date",
    "total_amount",
    "currency",
    "usd_amount",
]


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
    return merged.drop(columns=["rate_to_usd"]), merged.loc[fallback, _REPORT_COLUMNS].to_dict(
        "records"
    )


@task(name="convert-orders")
def convert_orders(orders: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    """Convert ``total_amount`` to USD as ``usd_amount``."""
    result, fallback_records = _convert_to_usd(orders, rates)
    TableArtifact(
        key=_ARTIFACT_KEY,
        description="Non-USD orders without a matching exchange rate (assumed USD)",
        table=fallback_records,
    ).create()
    return result
