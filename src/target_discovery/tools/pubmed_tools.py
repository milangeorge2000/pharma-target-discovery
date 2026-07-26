from __future__ import annotations

import json
import logging
import xml.etree.ElementTree as ET

import httpx

logger = logging.getLogger(__name__)

PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
_client: httpx.AsyncClient | None = None


def _client_get() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=30.0)
    return _client


async def search_pubmed(query: str, max_results: int = 20) -> str:
    client = _client_get()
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


async def fetch_abstract(pmid: str) -> str:
    client = _client_get()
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
