from __future__ import annotations

import logging
from typing import Any

from src.ingestion.tasks.api_clients import OpenFDAClient, RxNormClient

logger = logging.getLogger(__name__)


class DrugNormalizer:
    def __init__(self, rxnorm_client: RxNormClient):
        self._rxnorm = rxnorm_client
        self._cache: dict[str, list[str]] = {}

    async def resolve_rxcui(self, drug_name: str) -> list[str]:
        if drug_name in self._cache:
            return self._cache[drug_name]
        try:
            rxcuis = await self._rxnorm.get_rxcui(drug_name)
            self._cache[drug_name] = rxcuis
            return rxcuis
        except Exception as e:
            logger.warning(f"Failed to resolve RxCUI for '{drug_name}': {e}")
            return []

    async def ndc_to_rxcui(self, ndc: str) -> list[str]:
        cache_key = f"ndc:{ndc}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        try:
            rxcuis = await self._rxnorm.ndc_to_rxcui(ndc)
            self._cache[cache_key] = rxcuis
            return rxcuis
        except Exception as e:
            logger.warning(f"Failed to resolve NDC '{ndc}' to RxCUI: {e}")
            return []

    async def normalize_recall(self, recall: dict[str, Any]) -> dict[str, Any]:
        resolved_rxcuis = set()

        for ndc in recall.get("ndc_codes", []):
            rxcuis = await self.ndc_to_rxcui(ndc)
            resolved_rxcuis.update(rxcuis)

        for rxcui in recall.get("rxcuis", []):
            resolved_rxcuis.add(rxcui)

        for name in recall.get("generic_names", []):
            rxcuis = await self.resolve_rxcui(name)
            resolved_rxcuis.update(rxcuis)

        for name in recall.get("brand_names", []):
            rxcuis = await self.resolve_rxcui(name)
            resolved_rxcuis.update(rxcuis)

        recall["resolved_rxcuis"] = list(resolved_rxcuis)
        return recall

    async def normalize_shortage(self, shortage: dict[str, Any]) -> dict[str, Any]:
        resolved_rxcuis = set()

        drug_name = shortage.get("drug_name", "")
        if drug_name:
            rxcuis = await self.resolve_rxcui(drug_name)
            resolved_rxcuis.update(rxcuis)

        generic_name = shortage.get("generic_name", "")
        if generic_name:
            rxcuis = await self.resolve_rxcui(generic_name)
            resolved_rxcuis.update(rxcuis)

        for product in shortage.get("products", []):
            ndc = product.get("ndc_code", "")
            if ndc:
                rxcuis = await self.ndc_to_rxcui(ndc)
                resolved_rxcuis.update(rxcuis)

        shortage["resolved_rxcuis"] = list(resolved_rxcuis)
        return shortage

    async def normalize_ndc_record(self, ndc_record: dict[str, Any]) -> dict[str, Any]:
        ndc = ndc_record.get("ndc_code", "")
        rxcuis = await self.ndc_to_rxcui(ndc)

        if not rxcuis:
            name = ndc_record.get("non_proprietary_name", "") or ndc_record.get("proprietary_name", "")
            if name:
                rxcuis = await self.resolve_rxcui(name)

        ndc_record["resolved_rxcuis"] = rxcuis
        return ndc_record

    async def find_alternatives(self, rxcui: str) -> list[dict[str, Any]]:
        try:
            result = await self._rxnorm.get_alternatives(rxcui)
            concepts = result.get("allRelatedGroup", {}).get("conceptGroup", [])
            alternatives = []
            for group in concepts:
                for concept in group.get("conceptProperties", []):
                    alternatives.append({
                        "rxcui": concept.get("rxcui"),
                        "name": concept.get("name"),
                        "tty": concept.get("tty"),
                    })
            return alternatives
        except Exception as e:
            logger.warning(f"Failed to find alternatives for RxCUI {rxcui}: {e}")
            return []
