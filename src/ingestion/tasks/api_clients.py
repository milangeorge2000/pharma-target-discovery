from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

OPENFDA_BASE = "https://api.fda.gov"
RXNORM_BASE = "https://rxnav.nlm.nih.gov/REST"
DAILYMED_BASE = "https://api.nlm.nih.gov/dailymed"


class RateLimiter:
    def __init__(self, calls_per_minute: int = 120):
        self._interval = 60.0 / calls_per_minute
        self._lock = asyncio.Lock()
        self._last_call = 0.0

    async def acquire(self):
        async with self._lock:
            now = asyncio.get_event_loop().time()
            wait_time = self._interval - (now - self._last_call)
            if wait_time > 0:
                await asyncio.sleep(wait_time)
            self._last_call = asyncio.get_event_loop().time()


_rate_limiter = RateLimiter(calls_per_minute=100)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
async def _request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    await _rate_limiter.acquire()
    response = await client.request(method, url, params=params, headers=headers, timeout=30.0)
    response.raise_for_status()
    return response.json()


class OpenFDAClient:
    def __init__(self, api_key: str = ""):
        self._api_key = api_key
        self._client = httpx.AsyncClient(base_url=OPENFDA_BASE)

    def _params(self, **kwargs: Any) -> dict[str, Any]:
        p = {k: v for k, v in kwargs.items() if v is not None}
        if self._api_key:
            p["api_key"] = self._api_key
        return p

    async def get_drug_shortages(
        self, limit: int = 100, skip: int = 0
    ) -> dict[str, Any]:
        return await _request(
            self._client,
            "GET",
            "/drug/shortages.json",
            params=self._params(limit=limit, skip=skip),
        )

    async def get_recalls(
        self,
        search: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> dict[str, Any]:
        params = self._params(limit=limit, skip=skip)
        if search:
            params["search"] = search
        return await _request(self._client, "GET", "/drug/enforcement.json", params=params)

    async def get_warning_letters(
        self,
        search: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> dict[str, Any]:
        params = self._params(limit=limit, skip=skip)
        if search:
            params["search"] = search
        return await _request(self._client, "GET", "/drug/other/enforcement.json", params=params)

    async def get_ndc_directory(
        self,
        search: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> dict[str, Any]:
        params = self._params(limit=limit, skip=skip)
        if search:
            params["search"] = search
        return await _request(self._client, "GET", "/drug/ndc.json", params=params)

    async def get_drug_labels(
        self,
        search: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> dict[str, Any]:
        params = self._params(limit=limit, skip=skip)
        if search:
            params["search"] = search
        return await _request(self._client, "GET", "/drug/label.json", params=params)

    async def get_drug_events(
        self,
        search: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> dict[str, Any]:
        params = self._params(limit=limit, skip=skip)
        if search:
            params["search"] = search
        return await _request(self._client, "GET", "/drug/event.json", params=params)

    async def count(self, endpoint: str, search: str | None = None) -> int:
        params = self._params()
        if search:
            params["search"] = search
        result = await _request(self._client, "GET", f"/drug/{endpoint}.json", params=params)
        meta = result.get("meta", {})
        return meta.get("results", {}).get("total", 0)

    async def close(self):
        await self._client.aclose()


class RxNormClient:
    def __init__(self):
        self._client = httpx.AsyncClient(base_url=RXNORM_BASE)

    async def search_by_name(self, drug_name: str) -> dict[str, Any]:
        return await _request(
            self._client, "GET", f"/rxcui.json?name={drug_name}"
        )

    async def get_rxcui(self, drug_name: str) -> list[str]:
        result = await self.search_by_name(drug_name)
        ids = result.get("idGroup", {}).get("rxnormId", [])
        return ids

    async def get_properties(self, rxcui: str) -> dict[str, Any]:
        return await _request(
            self._client, "GET", f"/rxcui/{rxcui}/properties.json"
        )

    async def get_related(self, rxcui: str, relation: str = "IN") -> dict[str, Any]:
        return await _request(
            self._client, "GET", f"/rxcui/{rxcui}/related.json?tty={relation}"
        )

    async def get_alternatives(self, rxcui: str) -> dict[str, Any]:
        return await _request(
            self._client, "GET", f"/rxcui/{rxcui}/related.json?tty=IN&relation=has_ingredient"
        )

    async def ndc_to_rxcui(self, ndc: str) -> list[str]:
        normalized = ndc.replace("-", "")
        result = await _request(
            self._client, "GET", f"/rxcui.json?ndc={normalized}"
        )
        return result.get("idGroup", {}).get("rxnormId", [])

    async def close(self):
        await self._client.aclose()


class DailyMedClient:
    def __init__(self):
        self._client = httpx.AsyncClient(base_url=DAILYMED_BASE)

    async def search_drugs(
        self,
        search_term: str,
        drug_type: str = "human",
        limit: int = 50,
    ) -> dict[str, Any]:
        return await _request(
            self._client,
            "GET",
            f"/search/{drug_type}",
            params={"search_term": search_term, "pagesize": limit},
        )

    async def get_label(
        self,
        setid: str,
    ) -> dict[str, Any]:
        return await _request(
            self._client,
            "GET",
            f"/druglabel",
            params={"setid": setid},
        )

    async def get_label_sections(
        self,
        setid: str,
    ) -> dict[str, Any]:
        return await _request(
            self._client,
            "GET",
            f"/druglabel/sections",
            params={"setid": setid},
        )

    async def close(self):
        await self._client.aclose()


def get_all_clients(
    openfda_api_key: str = "",
) -> tuple[OpenFDAClient, RxNormClient, DailyMedClient]:
    return OpenFDAClient(api_key=openfda_api_key), RxNormClient(), DailyMedClient()
