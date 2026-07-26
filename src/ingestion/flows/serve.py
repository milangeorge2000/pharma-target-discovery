from __future__ import annotations

import asyncio
import logging

from prefect import flow, task
from prefect.logging import get_run_logger

from src.ingestion.flows.ingestion_flow import ingestion_flow

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@flow(name="pharma_supply_intel_serve")
async def serve_pipeline():
    logger = get_run_logger()
    logger.info("Deploying pharma supply intelligence pipeline...")

    await ingestion_flow(
        recall_limit=100,
        shortage_limit=100,
        warning_letter_limit=100,
        ndc_limit=100,
    )


if __name__ == "__main__":
    serve_pipeline.serve(
        name="pharma-hourly-polling",
        tags=["pharma", "supply-chain", "hourly"],
        interval=3600,
    )
