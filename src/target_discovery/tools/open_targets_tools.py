from __future__ import annotations

import json
import logging

import httpx

logger = logging.getLogger(__name__)

OPEN_TARGETS_BASE = "https://api.platform.opentargets.org/api/v4"
_client: httpx.AsyncClient | None = None


def _client_get() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=30.0)
    return _client


async def query_target_disease(disease_name: str) -> str:
    client = _client_get()
    query = f"""
    {{
      disease(efoId: "{disease_name}") {{
        id
        name
        associatedTargets(pageSize: 50) {{
          rows {{
            target {{
              id
              approvedSymbol
              approvedName
              proteinAnnotations {{
                uniprotId
                classes
              }}
            }}
            score
            datatypeScores {{
              id
              score
            }}
          }}
        }}
      }}
    }}
    """
    try:
        resp = await client.post(
            OPEN_TARGETS_BASE + "/graphql",
            json={"query": query},
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
        targets = data.get("data", {}).get("disease", {}).get("associatedTargets", {}).get("rows", [])
        results = []
        for row in targets[:30]:
            t = row.get("target", {})
            dt_scores = row.get("datatypeScores", [])
            results.append({
                "gene": t.get("approvedSymbol", ""),
                "protein": t.get("approvedName", ""),
                "uniprot_id": t.get("proteinAnnotations", {}).get("uniprotId", ""),
                "score": row.get("score", 0),
                "evidence_count": len(dt_scores),
                "data_types": [d.get("id", "") for d in dt_scores if d.get("score", 0) > 0],
            })
        results.sort(key=lambda x: x["score"], reverse=True)
        return json.dumps({"disease": disease_name, "targets": results, "total": len(results)})
    except Exception as e:
        logger.error(f"Open Targets query failed: {e}")
        return json.dumps({"error": str(e), "targets": []})


async def get_target_info(gene_symbol: str) -> str:
    client = _client_get()
    query = f"""
    {{
      target(ensemblId: "{gene_symbol}") {{
        approvedSymbol
        approvedName
        proteinAnnotations {{
          uniprotId
          classes
          functions
        }}
        tractability {{
          modality
          value
        }}
        knownDrugs {{
          rows {{
            drug {{
              name
              mechanismOfAction
            }}
            approved
            maxPhase
          }}
        }}
      }}
    }}
    """
    try:
        resp = await client.post(
            OPEN_TARGETS_BASE + "/graphql",
            json={"query": query},
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
        return json.dumps(data.get("data", {}).get("target", {}))
    except Exception as e:
        logger.error(f"Target info failed for {gene_symbol}: {e}")
        return json.dumps({"error": str(e)})
