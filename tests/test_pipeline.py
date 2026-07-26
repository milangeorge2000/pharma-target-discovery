from __future__ import annotations

import asyncio
import pytest

from src.ingestion.tasks.api_clients import OpenFDAClient, RxNormClient
from src.ingestion.tasks.transformers import (
    normalize_ndc,
    normalize_drug_name,
    transform_recall,
)


def test_normalize_ndc():
    assert normalize_ndc("1234567890") == "12345-678-90"
    assert normalize_ndc("12345-678-90") == "12345-678-90"
    assert normalize_ndc("12345678901") == "12345-6789-01"


def test_normalize_drug_name():
    assert normalize_drug_name("  Aspirin  ") == "aspirin"
    assert normalize_drug_name("Drug (Brand)") == "drug brand"


def test_transform_recall():
    sample_recall = {
        "recall_number": "R-2024-001",
        "classification": "CLASS_I",
        "reason_for_recall": "Contamination",
        "status": "Ongoing",
        "recalling_firm": "Pharma Corp",
        "report_date": "20240101",
        "openfda": {
            "product_ndc": ["12345-678"],
            "rxnorm": ["12345"],
            "brand_name": ["Brand Drug"],
            "generic_name": ["Generic Drug"],
            "manufacturer_name": ["Pharma Corp"],
        },
    }
    result = transform_recall(sample_recall)
    assert result["recall_number"] == "R-2024-001"
    assert result["recall_class"] == "CLASS_I"
    assert "12345" in result["rxcuis"]
    assert result["source"] == "openfda_recall"


@pytest.mark.asyncio
async def test_openfda_client_connection():
    client = OpenFDAClient()
    try:
        result = await client.get_recalls(limit=1)
        assert "results" in result
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_rxnorm_client_connection():
    client = RxNormClient()
    try:
        rxcuis = await client.get_rxcui("aspirin")
        assert isinstance(rxcuis, list)
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(test_openfda_client_connection())
    asyncio.run(test_rxnorm_client_connection())
    print("All connection tests passed!")
