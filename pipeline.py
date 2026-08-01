"""ETL orchestration: wire :mod:`assets` I/O tasks with :mod:`transforms`."""

from __future__ import annotations

import pandas as pd
from prefect import flow, get_run_logger

from assets import extract_raw, load_analytics
from transforms import convert_orders


@flow(name="shopdata-convert")
def convert_flow(source_db_path: str = "shopdata.db") -> pd.DataFrame:
    """Extract -> convert orders to USD -> load stub."""
    logger = get_run_logger()
    logger.info("convert_flow starting: source=%s", source_db_path)

    _, orders, rates = extract_raw(source_db_path)
    converted = convert_orders(orders, rates)
    load_analytics(converted, target_db_path="analytics.db")

    logger.info("convert_flow finished: orders=%d", len(converted))
    return converted


if __name__ == "__main__":
    convert_flow()