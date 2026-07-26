from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from prefect import flow, task
from prefect.logging import get_run_logger

from config.settings import settings
from src.ingestion.tasks.api_clients import OpenFDAClient, RxNormClient
from src.ingestion.tasks.transformers import (
    batch_transform,
    transform_recall,
    transform_shortage,
    transform_warning_letter,
    transform_ndc,
)
from src.knowledge_graph.neo4j_client import KnowledgeGraph
from src.normalization.entity_resolver import DrugNormalizer
from src.vector_db.qdrant_client import VectorStore
from src.vector_db.embeddings import (
    embed_texts,
    prepare_recall_for_embedding,
    prepare_shortage_for_embedding,
    prepare_warning_letter_for_embedding,
)

logger = logging.getLogger(__name__)


@task(retries=3, retry_delay_seconds=30, tags=["fda", "recalls"])
async def fetch_recalls(limit: int = 100, search: str | None = None) -> list[dict]:
    logger = get_run_logger()
    client = OpenFDAClient(api_key=settings.openfda_api_key)
    try:
        result = await client.get_recalls(search=search, limit=limit)
        results = result.get("results", [])
        logger.info(f"Fetched {len(results)} recall records")
        return results
    finally:
        await client.close()


@task(retries=3, retry_delay_seconds=30, tags=["fda", "shortages"])
async def fetch_shortages(limit: int = 100) -> list[dict]:
    logger = get_run_logger()
    client = OpenFDAClient(api_key=settings.openfda_api_key)
    try:
        result = await client.get_drug_shortages(limit=limit)
        results = result.get("results", [])
        logger.info(f"Fetched {len(results)} shortage records")
        return results
    finally:
        await client.close()


@task(retries=3, retry_delay_seconds=30, tags=["fda", "warning_letters"])
async def fetch_warning_letters(limit: int = 100, search: str | None = None) -> list[dict]:
    logger = get_run_logger()
    client = OpenFDAClient(api_key=settings.openfda_api_key)
    try:
        result = await client.get_warning_letters(search=search, limit=limit)
        results = result.get("results", [])
        logger.info(f"Fetched {len(results)} warning letter records")
        return results
    finally:
        await client.close()


@task(retries=3, retry_delay_seconds=30, tags=["fda", "ndc"])
async def fetch_ndc_directory(limit: int = 100, search: str | None = None) -> list[dict]:
    logger = get_run_logger()
    client = OpenFDAClient(api_key=settings.openfda_api_key)
    try:
        result = await client.get_ndc_directory(search=search, limit=limit)
        results = result.get("results", [])
        logger.info(f"Fetched {len(results)} NDC records")
        return results
    finally:
        await client.close()


@task(tags=["transform"])
def transform_recalls(raw_records: list[dict]) -> list[dict]:
    logger = get_run_logger()
    transformed = batch_transform(raw_records, transform_recall)
    logger.info(f"Transformed {len(transformed)} recalls")
    return transformed


@task(tags=["transform"])
def transform_shortages(raw_records: list[dict]) -> list[dict]:
    logger = get_run_logger()
    transformed = batch_transform(raw_records, transform_shortage)
    logger.info(f"Transformed {len(transformed)} shortages")
    return transformed


@task(tags=["transform"])
def transform_warning_letters(raw_records: list[dict]) -> list[dict]:
    logger = get_run_logger()
    transformed = batch_transform(raw_records, transform_warning_letter)
    logger.info(f"Transformed {len(transformed)} warning letters")
    return transformed


@task(tags=["transform"])
def transform_ndc_records(raw_records: list[dict]) -> list[dict]:
    logger = get_run_logger()
    transformed = batch_transform(raw_records, transform_ndc)
    logger.info(f"Transformed {len(transformed)} NDC records")
    return transformed


@task(tags=["normalize"])
async def normalize_recalls(recalls: list[dict]) -> list[dict]:
    logger = get_run_logger()
    rxnorm = RxNormClient()
    normalizer = DrugNormalizer(rxnorm)
    try:
        normalized = []
        for recall in recalls:
            normalized.append(await normalizer.normalize_recall(recall))
        logger.info(f"Normalized {len(normalized)} recalls with RxCUI resolution")
        return normalized
    finally:
        await rxnorm.close()


@task(tags=["normalize"])
async def normalize_shortages(shortages: list[dict]) -> list[dict]:
    logger = get_run_logger()
    rxnorm = RxNormClient()
    normalizer = DrugNormalizer(rxnorm)
    try:
        normalized = []
        for shortage in shortages:
            normalized.append(await normalizer.normalize_shortage(shortage))
        logger.info(f"Normalized {len(normalized)} shortages with RxCUI resolution")
        return normalized
    finally:
        await rxnorm.close()


@task(tags=["load", "neo4j"])
async def load_recalls_to_graph(recalls: list[dict]) -> int:
    logger = get_run_logger()
    kg = KnowledgeGraph()
    try:
        loaded = 0
        for recall in recalls:
            await kg.upsert_recall(recall)

            for manufacturer in recall.get("manufacturers", []):
                await kg.upsert_manufacturer({"name": manufacturer})
                await kg.link_recall_manufacturer(recall["recall_number"], manufacturer)

            for rxcui in recall.get("resolved_rxcuis", []):
                await kg.upsert_drug({
                    "rxcui": rxcui,
                    "name": recall.get("brand_names", [""])[0] if recall.get("brand_names") else "",
                    "generic_name": recall.get("generic_names", [""])[0] if recall.get("generic_names") else "",
                })
                await kg.link_recall_drug(recall["recall_number"], rxcui)

            loaded += 1
        logger.info(f"Loaded {loaded} recalls into Neo4j")
        return loaded
    finally:
        await kg.close()


@task(tags=["load", "neo4j"])
async def load_shortages_to_graph(shortages: list[dict]) -> int:
    logger = get_run_logger()
    kg = KnowledgeGraph()
    try:
        loaded = 0
        for shortage in shortages:
            await kg.upsert_shortage(shortage)

            company = shortage.get("company", "")
            if company:
                await kg.upsert_manufacturer({"name": company})

            loaded += 1
        logger.info(f"Loaded {loaded} shortages into Neo4j")
        return loaded
    finally:
        await kg.close()


@task(tags=["load", "neo4j"])
async def load_warning_letters_to_graph(wls: list[dict]) -> int:
    logger = get_run_logger()
    kg = KnowledgeGraph()
    try:
        loaded = 0
        for wl in wls:
            await kg.upsert_warning_letter(wl)

            company = wl.get("company", "")
            if company:
                await kg.upsert_manufacturer({"name": company})
                await kg.link_warning_letter_manufacturer(wl["letter_id"], company)

            loaded += 1
        logger.info(f"Loaded {loaded} warning letters into Neo4j")
        return loaded
    finally:
        await kg.close()


@task(tags=["load", "qdrant"])
async def load_recalls_to_vector_db(recalls: list[dict]) -> int:
    logger = get_run_logger()
    vs = VectorStore()
    try:
        texts = [prepare_recall_for_embedding(r) for r in recalls]
        if not texts:
            return 0
        embeddings = embed_texts(texts)
        payloads = [
            {
                "event_id": r.get("event_id", ""),
                "recall_number": r.get("recall_number", ""),
                "recall_class": r.get("recall_class", ""),
                "event_type": "recall",
                "recalling_firm": r.get("recalling_firm", ""),
                "report_date": str(r.get("report_date", "")),
                "text_content": t,
            }
            for r, t in zip(recalls, texts)
        ]
        ids = [r.get("event_id", "") for r in recalls]
        await vs.upsert_documents_batch("supply_events", embeddings, payloads, ids)
        logger.info(f"Loaded {len(recalls)} recalls into Qdrant")
        return len(recalls)
    finally:
        await vs.close()


@task(tags=["load", "qdrant"])
async def load_shortages_to_vector_db(shortages: list[dict]) -> int:
    logger = get_run_logger()
    vs = VectorStore()
    try:
        texts = [prepare_shortage_for_embedding(s) for s in shortages]
        if not texts:
            return 0
        embeddings = embed_texts(texts)
        payloads = [
            {
                "event_id": s.get("event_id", ""),
                "drug_name": s.get("drug_name", ""),
                "company": s.get("company", ""),
                "status": s.get("status", ""),
                "event_type": "shortage",
                "text_content": t,
            }
            for s, t in zip(shortages, texts)
        ]
        ids = [s.get("event_id", "") for s in shortages]
        await vs.upsert_documents_batch("supply_events", embeddings, payloads, ids)
        logger.info(f"Loaded {len(shortages)} shortages into Qdrant")
        return len(shortages)
    finally:
        await vs.close()


@task(tags=["load", "qdrant"])
async def load_warning_letters_to_vector_db(wls: list[dict]) -> int:
    logger = get_run_logger()
    vs = VectorStore()
    try:
        texts = [prepare_warning_letter_for_embedding(w) for w in wls]
        if not texts:
            return 0
        embeddings = embed_texts(texts)
        payloads = [
            {
                "event_id": w.get("event_id", ""),
                "letter_id": w.get("letter_id", ""),
                "company": w.get("company", ""),
                "event_type": "warning_letter",
                "text_content": t,
            }
            for w, t in zip(wls, texts)
        ]
        ids = [w.get("event_id", "") for w in wls]
        await vs.upsert_documents_batch("supply_events", embeddings, payloads, ids)
        logger.info(f"Loaded {len(wls)} warning letters into Qdrant")
        return len(wls)
    finally:
        await vs.close()


@task(tags=["init"])
async def init_stores():
    logger = get_run_logger()
    kg = KnowledgeGraph()
    vs = VectorStore()
    try:
        await kg.init_schema()
        await vs.init_collections()
        logger.info("All stores initialized")
    finally:
        await kg.close()
        await vs.close()


@flow(name="pharma_supply_intel_ingestion", log_prints=True)
async def ingestion_flow(
    recall_limit: int = 100,
    shortage_limit: int = 100,
    warning_letter_limit: int = 100,
    ndc_limit: int = 100,
):
    logger = get_run_logger()
    logger.info(f"Starting ingestion flow at {datetime.utcnow().isoformat()}")

    await init_stores()

    raw_recalls = await fetch_recalls(limit=recall_limit)
    raw_shortages = await fetch_shortages(limit=shortage_limit)
    raw_wls = await fetch_warning_letters(limit=warning_letter_limit)
    raw_ndcs = await fetch_ndc_directory(limit=ndc_limit)

    recalls = transform_recalls(raw_recalls)
    shortages = transform_shortages(raw_shortages)
    wls = transform_warning_letters(raw_wls)
    ndcs = transform_ndc_records(raw_ndcs)

    recalls = await normalize_recalls(recalls)
    shortages = await normalize_shortages(shortages)

    await load_recalls_to_graph(recalls)
    await load_shortages_to_graph(shortages)
    await load_warning_letters_to_graph(wls)

    await load_recalls_to_vector_db(recalls)
    await load_shortages_to_vector_db(shortages)
    await load_warning_letters_to_vector_db(wls)

    logger.info("Ingestion flow completed successfully")


if __name__ == "__main__":
    asyncio.run(ingestion_flow())
