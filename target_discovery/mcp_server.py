from __future__ import annotations

import json
import logging
import xml.etree.ElementTree as ET
from typing import Any

import httpx
from fastmcp import FastMCP

from target_discovery.config.settings import settings

logger = logging.getLogger(__name__)

mcp = FastMCP("target-discovery-mcp", port=settings.mcp_port)

PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
OPEN_TARGETS_BASE = "https://api.platform.opentargets.org/api/v4"
CLINICAL_TRIALS_BASE = "https://clinicaltrials.gov/api/v2"
DRUGCENTRAL_BASE = "https://api.drugcentral.org"
OPENFDA_BASE = "https://api.fda.gov"

_http_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=30.0)
    return _http_client


@mcp.tool()
async def search_pubmed(query: str, max_results: int = 20) -> str:
    client = get_client()
    params = {
        "db": "pubmed",
        "term": query,
        "retmax": min(max_results, 100),
        "retmode": "json",
        "sort": "date",
    }
    try:
        resp = await client.get(f"{PUBMED_BASE}/esearch.fcgi", params=params)
        resp.raise_for_status()
        data = resp.json()
        ids = data.get("esearchresult", {}).get("idlist", [])
        if not ids:
            return json.dumps({"results": [], "total": 0})

        fetch_params = {
            "db": "pubmed",
            "id": ",".join(ids[:10]),
            "retmode": "xml",
            "rettype": "abstract",
        }
        fetch_resp = await client.get(f"{PUBMED_BASE}/efetch.fcgi", params=fetch_params)
        fetch_resp.raise_for_status()
        root = ET.fromstring(fetch_resp.text)

        results = []
        for article in root.findall(".//PubmedArticle")[:max_results]:
            pmid = article.findtext(".//PMID", "")
            title = article.findtext(".//ArticleTitle", "")
            abstract = article.findtext(".//AbstractText", "")
            results.append({
                "pmid": pmid,
                "title": title,
                "abstract_snippet": abstract[:500] if abstract else "",
            })

        return json.dumps({"results": results, "total": len(results)})
    except Exception as e:
        logger.error(f"PubMed search failed: {e}")
        return json.dumps({"error": str(e), "results": []})


@mcp.tool()
async def fetch_abstract(pmid: str) -> str:
    client = get_client()
    params = {"db": "pubmed", "id": pmid, "retmode": "xml", "rettype": "abstract"}
    try:
        resp = await client.get(f"{PUBMED_BASE}/efetch.fcgi", params=params)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        title = root.findtext(".//ArticleTitle", "")
        abstract = root.findtext(".//AbstractText", "")
        journal = root.findtext(".//Journal/Title", "")
        year = root.findtext(".//PubDate/Year", "")
        authors = []
        for author in root.findall(".//Author"):
            last = author.findtext("LastName", "")
            fore = author.findtext("ForeName", "")
            if last or fore:
                authors.append(f"{fore} {last}".strip())
        return json.dumps({
            "pmid": pmid,
            "title": title,
            "abstract": abstract,
            "journal": journal,
            "year": year,
            "authors": authors[:5],
        })
    except Exception as e:
        logger.error(f"Fetch abstract failed for {pmid}: {e}")
        return json.dumps({"error": str(e)})


@mcp.tool()
async def query_target_disease(disease_name: str) -> str:
    client = get_client()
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


@mcp.tool()
async def get_target_info(gene_symbol: str) -> str:
    client = get_client()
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


@mcp.tool()
async def search_trials(condition: str, gene: str = "", status: str = "") -> str:
    client = get_client()
    params: dict[str, Any] = {
        "query.cond": condition,
        "pageSize": 50,
        "fields": "NCTId|BriefTitle|OverallStatus|Phase|StartDate|CompletionDate|CentralContactName|LeadSponsorName|InterventionName|Condition",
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


@mcp.tool()
async def get_trial_details(nct_id: str) -> str:
    client = get_client()
    params = {
        "query.term": nct_id,
        "fields": "NCTId|BriefTitle|OfficialTitle|OverallStatus|Phase|StartDate|CompletionDate|PrimaryCompletionDate|LeadSponsorName|InterventionName|Condition|EligibilityCriteria|CentralContactName|CentralContactPhone|CentralContactEMail",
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


@mcp.tool()
async def search_drugcentral(target_gene: str) -> str:
    client = get_client()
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


@mcp.tool()
async def search_openfda(drug_name: str, endpoint: str = "drug/drugsfda.json") -> str:
    client = get_client()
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


@mcp.tool()
async def query_neo4j(cypher: str, params: str = "{}") -> str:
    from neo4j import AsyncGraphDatabase
    try:
        driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        async with driver.session(database=settings.neo4j_database) as session:
            result = await session.run(cypher, json.loads(params))
            records = [dict(record) async for record in result]
        await driver.close()
        return json.dumps({"records": records, "total": len(records)})
    except Exception as e:
        logger.error(f"Neo4j query failed: {e}")
        return json.dumps({"error": str(e), "records": []})


@mcp.tool()
async def write_to_neo4j(cypher: str, params: str = "{}") -> str:
    from neo4j import AsyncGraphDatabase
    try:
        driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        async with driver.session(database=settings.neo4j_database) as session:
            result = await session.run(cypher, json.loads(params))
            summary = await result.consume()
        await driver.close()
        return json.dumps({
            "counters": {
                "nodes_created": summary.counters.nodes_created,
                "relationships_created": summary.counters.relationships_created,
            }
        })
    except Exception as e:
        logger.error(f"Neo4j write failed: {e}")
        return json.dumps({"error": str(e)})


def run_mcp_server() -> None:
    logger.info(f"Starting MCP server on port {settings.mcp_port}")
    mcp.run()


if __name__ == "__main__":
    logging.basicConfig(level=settings.log_level)
    run_mcp_server()
