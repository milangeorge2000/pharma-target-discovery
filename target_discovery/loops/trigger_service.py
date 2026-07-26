from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime
from typing import Any, Callable

import httpx

from target_discovery.config.settings import settings
from target_discovery.schemas.models import TriggerEvent

logger = logging.getLogger(__name__)


class TriggerService:
    def __init__(self):
        self._listeners: list[Callable[[TriggerEvent], None]] = []
        self._running = False
        self._cursor_dir = os.path.join(settings.trace_dir, "cursors")
        os.makedirs(self._cursor_dir, exist_ok=True)

    def on_trigger(self, listener: Callable[[TriggerEvent], None]) -> None:
        self._listeners.append(listener)

    def _fire(self, event: TriggerEvent) -> None:
        logger.info(
            f"Trigger fired: type={event.trigger_type} disease={event.disease} "
            f"event_id={event.event_id}"
        )
        for listener in self._listeners:
            try:
                listener(event)
            except Exception as e:
                logger.error(f"Listener failed: {e}")

    def _get_cursor(self, source: str) -> str | None:
        path = os.path.join(self._cursor_dir, f"{source}.cursor")
        if os.path.exists(path):
            with open(path) as f:
                return f.read().strip()
        return None

    def _set_cursor(self, source: str, cursor: str) -> None:
        path = os.path.join(self._cursor_dir, f"{source}.cursor")
        with open(path, "w") as f:
            f.write(cursor)

    async def _check_pubmed(self, disease: str) -> int:
        cursor_key = f"pubmed_{disease.lower().replace(' ', '_')}"
        last_pmid = self._get_cursor(cursor_key)
        url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
        params = {
            "db": "pubmed",
            "term": f"{disease} AND (gene OR target OR mechanism)",
            "retmax": 5,
            "retmode": "json",
            "sort": "date",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
                ids = data.get("esearchresult", {}).get("idlist", [])
                if not ids:
                    return 0
                latest = ids[0]
                if last_pmid and latest == last_pmid:
                    return 0
                self._set_cursor(cursor_key, latest)
                return len(ids)
            except Exception as e:
                logger.warning(f"PubMed check failed: {e}")
                return 0

    async def _check_clinical_trials(self, disease: str) -> int:
        cursor_key = f"trials_{disease.lower().replace(' ', '_')}"
        last_count = self._get_cursor(cursor_key)
        url = "https://clinicaltrials.gov/api/v2/studies"
        params = {
            "query.cond": disease,
            "pageSize": 1,
            "format": "json",
            "sort": "LastUpdatePostDate",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
                total = data.get("totalCount", 0)
                if last_count and str(total) == last_count:
                    return 0
                self._set_cursor(cursor_key, str(total))
                return total
            except Exception as e:
                logger.warning(f"Trials check failed: {e}")
                return 0

    async def poll(self, disease: str) -> TriggerEvent | None:
        new_pubmed = await self._check_pubmed(disease)
        new_trials = await self._check_clinical_trials(settings.default_disease)

        context: dict[str, Any] = {}
        if new_pubmed > 0:
            context["new_pubmed_papers"] = new_pubmed
        if new_trials:
            context["new_trials_count"] = new_trials

        if context:
            event = TriggerEvent(
                event_id=f"trg-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                disease=disease,
                trigger_type="poll",
                context=context,
            )
            return event
        return None

    async def manual_trigger(self, disease: str, context: dict[str, Any] | None = None) -> TriggerEvent:
        event = TriggerEvent(
            event_id=f"trg-manual-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            disease=disease,
            trigger_type="manual",
            context=context or {},
        )
        self._fire(event)
        return event

    async def start_polling(self, disease: str, interval_hours: int | None = None) -> None:
        interval = interval_hours or settings.trigger_interval_hours
        self._running = True
        logger.info(f"Polling started for '{disease}' every {interval}h")
        while self._running:
            event = await self.poll(disease)
            if event:
                self._fire(event)
            await asyncio.sleep(interval * 3600)

    def stop(self) -> None:
        self._running = False
        logger.info("Polling stopped")
