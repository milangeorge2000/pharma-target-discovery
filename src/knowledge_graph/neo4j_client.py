from __future__ import annotations

import logging
from typing import Any

from neo4j import AsyncGraphDatabase

from config.settings import settings

logger = logging.getLogger(__name__)

SCHEMA_QUERIES = [
    "CREATE CONSTRAINT drug_rxcui IF NOT EXISTS FOR (d:Drug) REQUIRE d.rxcui IS UNIQUE",
    "CREATE CONSTRAINT drug_ndc IF NOT EXISTS FOR (d:Drug) REQUIRE d.ndc_code IS UNIQUE",
    "CREATE CONSTRAINT manufacturer_name IF NOT EXISTS FOR (m:Manufacturer) REQUIRE m.name IS UNIQUE",
    "CREATE CONSTRAINT facility_id IF NOT EXISTS FOR (f:Facility) REQUIRE f.fei_number IS UNIQUE",
    "CREATE CONSTRAINT recall_number IF NOT EXISTS FOR (r:Recall) REQUIRE r.recall_number IS UNIQUE",
    "CREATE CONSTRAINT shortage_id IF NOT EXISTS FOR (s:Shortage) REQUIRE s.event_id IS UNIQUE",
    "CREATE CONSTRAINT warning_letter_id IF NOT EXISTS FOR (w:WarningLetter) REQUIRE w.letter_id IS UNIQUE",
    "CREATE INDEX drug_name_idx IF NOT EXISTS FOR (d:Drug) ON (d.name)",
    "CREATE INDEX recall_date_idx IF NOT EXISTS FOR (r:Recall) ON (r.report_date)",
    "CREATE INDEX shortage_status_idx IF NOT EXISTS FOR (s:Shortage) ON (s.status)",
]


class KnowledgeGraph:
    def __init__(self):
        self._driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )

    async def init_schema(self):
        async with self._driver.session() as session:
            for query in SCHEMA_QUERIES:
                await session.run(query)
        logger.info("Neo4j schema initialized")

    async def upsert_drug(self, drug: dict[str, Any]) -> None:
        query = """
        MERGE (d:Drug {rxcui: $rxcui})
        ON CREATE SET
            d.ndc_code = $ndc_code,
            d.name = $name,
            d.generic_name = $generic_name,
            d.dosage_form = $dosage_form,
            d.marketing_status = $marketing_status,
            d.created_at = datetime()
        ON MATCH SET
            d.ndc_code = $ndc_code,
            d.name = $name,
            d.generic_name = $generic_name,
            d.dosage_form = $dosage_form,
            d.marketing_status = $marketing_status,
            d.updated_at = datetime()
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "rxcui": drug.get("rxcui", ""),
                "ndc_code": drug.get("ndc_code", ""),
                "name": drug.get("name", ""),
                "generic_name": drug.get("generic_name", ""),
                "dosage_form": drug.get("dosage_form", ""),
                "marketing_status": drug.get("marketing_status", ""),
            })

    async def upsert_manufacturer(self, manufacturer: dict[str, Any]) -> None:
        query = """
        MERGE (m:Manufacturer {name: $name})
        ON CREATE SET
            m.fei_number = $fei_number,
            m.country = $country,
            m.created_at = datetime()
        ON MATCH SET
            m.fei_number = $fei_number,
            m.country = $country,
            m.updated_at = datetime()
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "name": manufacturer.get("name", ""),
                "fei_number": manufacturer.get("fei_number", ""),
                "country": manufacturer.get("country", ""),
            })

    async def link_drug_manufacturer(self, drug_rxcui: str, manufacturer_name: str) -> None:
        query = """
        MATCH (d:Drug {rxcui: $drug_rxcui})
        MATCH (m:Manufacturer {name: $manufacturer_name})
        MERGE (d)-[:MANUFACTURED_BY {source: 'openfda', last_updated: datetime()}]->(m)
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "drug_rxcui": drug_rxcui,
                "manufacturer_name": manufacturer_name,
            })

    async def upsert_recall(self, recall: dict[str, Any]) -> None:
        query = """
        MERGE (r:Recall {recall_number: $recall_number})
        ON CREATE SET
            r.event_id = $event_id,
            r.class = $recall_class,
            r.reason = $reason,
            r.status = $status,
            r.recalling_firm = $recalling_firm,
            r.report_date = $report_date,
            r.distribution = $distribution,
            r.created_at = datetime()
        ON MATCH SET
            r.class = $recall_class,
            r.reason = $reason,
            r.status = $status,
            r.updated_at = datetime()
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "recall_number": recall.get("recall_number", ""),
                "event_id": recall.get("event_id", ""),
                "recall_class": recall.get("recall_class", ""),
                "reason": recall.get("reason", ""),
                "status": recall.get("status", ""),
                "recalling_firm": recall.get("recalling_firm", ""),
                "report_date": recall.get("report_date"),
                "distribution": recall.get("distribution", ""),
            })

    async def link_recall_drug(self, recall_number: str, drug_rxcui: str) -> None:
        query = """
        MATCH (d:Drug {rxcui: $drug_rxcui})
        MATCH (r:Recall {recall_number: $recall_number})
        MERGE (d)-[:RECALLED_IN {source: 'openfda'}]->(r)
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "drug_rxcui": drug_rxcui,
                "recall_number": recall_number,
            })

    async def link_recall_manufacturer(self, recall_number: str, manufacturer_name: str) -> None:
        query = """
        MATCH (r:Recall {recall_number: $recall_number})
        MATCH (m:Manufacturer {name: $manufacturer_name})
        MERGE (r)-[:ISSUED_BY]->(m)
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "recall_number": recall_number,
                "manufacturer_name": manufacturer_name,
            })

    async def upsert_shortage(self, shortage: dict[str, Any]) -> None:
        query = """
        MERGE (s:Shortage {event_id: $event_id})
        ON CREATE SET
            s.drug_name = $drug_name,
            s.generic_name = $generic_name,
            s.company = $company,
            s.status = $status,
            s.shortage_reason = $shortage_reason,
            s.estimated_resolution = $estimated_resolution,
            s.created_at = datetime()
        ON MATCH SET
            s.status = $status,
            s.shortage_reason = $shortage_reason,
            s.updated_at = datetime()
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "event_id": shortage.get("event_id", ""),
                "drug_name": shortage.get("drug_name", ""),
                "generic_name": shortage.get("generic_name", ""),
                "company": shortage.get("company", ""),
                "status": shortage.get("status", ""),
                "shortage_reason": shortage.get("shortage_reason", ""),
                "estimated_resolution": shortage.get("estimated_resolution"),
            })

    async def upsert_warning_letter(self, wl: dict[str, Any]) -> None:
        query = """
        MERGE (w:WarningLetter {letter_id: $letter_id})
        ON CREATE SET
            w.issue_date = $issue_date,
            w.title = $title,
            w.url = $url,
            w.created_at = datetime()
        ON MATCH SET
            w.title = $title,
            w.url = $url,
            w.updated_at = datetime()
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "letter_id": wl.get("letter_id", ""),
                "issue_date": wl.get("issue_date"),
                "title": wl.get("title", ""),
                "url": wl.get("url", ""),
            })

    async def link_warning_letter_manufacturer(self, letter_id: str, manufacturer_name: str) -> None:
        query = """
        MATCH (w:WarningLetter {letter_id: $letter_id})
        MATCH (m:Manufacturer {name: $manufacturer_name})
        MERGE (w)-[:ISSUED_TO]->(m)
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "letter_id": letter_id,
                "manufacturer_name": manufacturer_name,
            })

    async def link_alternatives(self, rxcui_1: str, rxcui_2: str, basis: str = "THERAPEUTIC") -> None:
        query = """
        MATCH (d1:Drug {rxcui: $rxcui_1})
        MATCH (d2:Drug {rxcui: $rxcui_2})
        MERGE (d1)-[:ALTERNATIVE_TO {basis: $basis, source: 'rxnorm'}]->(d2)
        """
        async with self._driver.session() as session:
            await session.run(query, parameters={
                "rxcui_1": rxcui_1,
                "rxcui_2": rxcui_2,
                "basis": basis,
            })

    async def get_drug_features(self, rxcui: str) -> dict[str, Any]:
        query = """
        MATCH (d:Drug {rxcui: $rxcui})
        OPTIONAL MATCH (d)-[:MANUFACTURED_BY]->(m:Manufacturer)
        OPTIONAL MATCH (d)-[:ALTERNATIVE_TO]->(alt:Drug)
        OPTIONAL MATCH (d)-[:RECALLED_IN]->(r:Recall)
        OPTIONAL MATCH (m)<-[:ISSUED_TO]-(w:WarningLetter)
        RETURN d.name AS drug_name,
               count(DISTINCT m) AS manufacturer_count,
               count(DISTINCT alt) AS alternative_count,
               count(DISTINCT r) AS recall_count,
               count(DISTINCT w) AS warning_letter_count
        """
        async with self._driver.session() as session:
            result = await session.run(query, parameters={"rxcui": rxcui})
            record = await result.single()
            if record:
                return dict(record)
            return {}

    async def get_all_drug_features(self) -> list[dict[str, Any]]:
        query = """
        MATCH (d:Drug)
        OPTIONAL MATCH (d)-[:MANUFACTURED_BY]->(m:Manufacturer)
        OPTIONAL MATCH (d)-[:ALTERNATIVE_TO]->(alt:Drug)
        OPTIONAL MATCH (d)-[:RECALLED_IN]->(r:Recall)
        OPTIONAL MATCH (m)<-[:ISSUED_TO]-(w:WarningLetter)
        OPTIONAL MATCH (d)-[sh:HAS_SHORTAGE]->(s:Shortage)
        RETURN d.rxcui AS rxcui,
               d.name AS drug_name,
               count(DISTINCT m) AS manufacturer_count,
               count(DISTINCT alt) AS alternative_count,
               count(DISTINCT r) AS recall_count,
               count(DISTINCT w) AS warning_letter_count,
               count(DISTINCT s) AS shortage_count
        """
        async with self._driver.session() as session:
            result = await session.run(query)
            return [dict(record) async for record in result]

    async def close(self):
        await self._driver.close()
