from __future__ import annotations

import json
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

CLINICAL_TRIALS_BASE = "https://clinicaltrials.gov/api/v2"
_client: httpx.AsyncClient | None = None


def _client_get() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=30.0)
    return _client


async def search_trials(condition: str, gene: str = "", status: str = "") -> str:
    client = _client_get()
    params: dict[str, Any] = {
        "query.cond": condition,
        "pageSize": 50,
        "fields": "NCTId|BriefTitle|OverallStatus|Phase|StartDate|CompletionDate|LeadSponsorName|InterventionName|Condition",
        "format": "json",
    }
    if status:
        params["filter.overallStatus"] = status
    if gene:
        params["query.intr"] = gene
    try:
        resp = await client.get(f"{CLINICAL_TRIALS_BASE}/studies", params=params)
        resp.raise_for_status()
        data = resp.json()
        studies = data.get("studies", [])
        results = []
        for s in studies:
            proto = s.get("protocolSection", {})
            id_mod = proto.get("identificationModule", {})
            status_mod = proto.get("statusModule", {})
            design_mod = proto.get("designModule", {})
            arms = proto.get("armsInterventionsModule", {})
            results.append({
                "nct_id": id_mod.get("nctId", ""),
                "title": id_mod.get("briefTitle", ""),
                "status": status_mod.get("overallStatus", ""),
                "phase": design_mod.get("phases", [""])[0] if design_mod.get("phases") else "",
                "interventions": [i.get("name", "") for i in arms.get("interventions", [])],
                "sponsor": id_mod.get("organization", {}).get("fullName", ""),
            })
        return json.dumps({"condition": condition, "studies": results, "total": len(results)})
    except Exception as e:
        logger.error(f"Trial search failed: {e}")
        return json.dumps({"error": str(e), "studies": []})


async def get_trial_details(nct_id: str) -> str:
    client = _client_get()
    params = {
        "query.term": nct_id,
        "fields": "NCTId|BriefTitle|OfficialTitle|OverallStatus|Phase|StartDate|CompletionDate|PrimaryCompletionDate|LeadSponsorName|InterventionName|Condition|EligibilityCriteria",
        "format": "json",
    }
    try:
        resp = await client.get(f"{CLINICAL_TRIALS_BASE}/studies", params=params)
        resp.raise_for_status()
        data = resp.json()
        studies = data.get("studies", [])
        if not studies:
            return json.dumps({"error": "not found"})
        return json.dumps(studies[0])
    except Exception as e:
        logger.error(f"Trial details failed for {nct_id}: {e}")
        return json.dumps({"error": str(e)})
