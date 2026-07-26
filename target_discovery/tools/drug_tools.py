from __future__ import annotations

import json
import logging

import httpx

logger = logging.getLogger(__name__)

DRUGCENTRAL_BASE = "https://api.drugcentral.org"
OPENFDA_BASE = "https://api.fda.gov"
_client: httpx.AsyncClient | None = None


def _client_get() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=30.0)
    return _client


async def search_drugcentral(target_gene: str) -> str:
    client = _client_get()
    try:
        resp = await client.get(
            f"{DRUGCENTRAL_BASE}/drugs",
            params={"target": target_gene, "format": "json"},
        )
        if resp.status_code == 200:
            data = resp.json()
            results = []
            for drug in (data if isinstance(data, list) else data.get("results", [])):
                results.append({
                    "drug_name": drug.get("name", ""),
                    "mechanism": drug.get("mechanism", ""),
                    "target_gene": target_gene,
                    "approval_status": "approved" if drug.get("approved") else "investigational",
                    "year_approved": drug.get("year_approved"),
                })
            return json.dumps({"target": target_gene, "drugs": results, "total": len(results)})
        return json.dumps({"target": target_gene, "drugs": [], "total": 0})
    except Exception as e:
        logger.error(f"DrugCentral search failed: {e}")
        return json.dumps({"error": str(e), "drugs": []})


async def search_openfda(drug_name: str, endpoint: str = "drug/drugsfda.json") -> str:
    client = _client_get()
    params = {
        "search": f'products.brand_name:"{drug_name}" OR products.generic_name:"{drug_name}"',
        "limit": 10,
    }
    try:
        resp = await client.get(f"{OPENFDA_BASE}/{endpoint}", params=params)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results", [])
        processed = []
        for r in results[:5]:
            products = r.get("products", [])
            for p in products[:3]:
                processed.append({
                    "brand_name": p.get("brand_name", ""),
                    "generic_name": p.get("generic_name", ""),
                    "application_number": r.get("application_number", ""),
                    "sponsor_name": r.get("sponsor_name", ""),
                    "dosage_form": p.get("dosage_form", ""),
                    "route": p.get("route", ""),
                    "marketing_status": p.get("marketing_status", ""),
                })
        return json.dumps({"drug": drug_name, "results": processed, "total": len(processed)})
    except Exception as e:
        logger.error(f"OpenFDA search failed: {e}")
        return json.dumps({"error": str(e), "results": []})
