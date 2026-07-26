from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any

from target_discovery.config.harness_config import HarnessConfig, load_config
from target_discovery.config.settings import settings

logger = logging.getLogger(__name__)


def load_traces(limit: int | None = None) -> list[dict[str, Any]]:
    trace_dir = settings.trace_dir
    if not os.path.exists(trace_dir):
        return []
    files = sorted(
        [f for f in os.listdir(trace_dir) if f.endswith(".json")],
        key=lambda f: os.path.getmtime(os.path.join(trace_dir, f)),
        reverse=True,
    )
    limit = limit or settings.max_traces_for_analysis
    traces = []
    for f in files[:limit]:
        try:
            with open(os.path.join(trace_dir, f)) as fp:
                traces.append(json.load(fp))
        except Exception as e:
            logger.warning(f"Failed to load {f}: {e}")
    return traces


def _analysis_history_path() -> str:
    path = os.path.join(settings.config_dir, "analysis_history.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def _load_analysis_history() -> list[dict[str, Any]]:
    path = _analysis_history_path()
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            return []
    return []


def _save_analysis_entry(
    trace_count: int,
    old_config: HarnessConfig,
    new_config: HarnessConfig,
    recommendations: dict[str, Any],
) -> None:
    history = _load_analysis_history()
    entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "trace_count": trace_count,
        "old_version": old_config.version,
        "new_version": new_config.version,
        "recommendations": {
            k: v for k, v in recommendations.items()
            if k not in ("skill_update_suggestions",)
        },
        "changes": new_config.update_history[-1] if new_config.update_history else {},
    }
    history.append(entry)
    with open(_analysis_history_path(), "w") as f:
        json.dump(history, f, indent=2, default=str)
    logger.info(f"Analysis history saved (entry #{len(history)})")


async def run_hill_climbing(
    force: bool = False,
    trace_limit: int | None = None,
    on_update: Any = None,
) -> HarnessConfig:
    traces = load_traces(limit=trace_limit)
    if len(traces) < 2 and not force:
        logger.info(
            f"Only {len(traces)} traces available, need 2+ for analysis. "
            "Use force=True to override."
        )
        return load_config()

    if on_update:
        on_update({
            "type": "status",
            "message": f"Analyzing {len(traces)} traces...",
        })

    old_config = load_config()

    if on_update:
        on_update({
            "type": "status",
            "message": f"Running hill climb on config v{old_config.version}...",
        })

    recommendations = await run_analysis(traces)
    new_config = await apply_recommendations(recommendations, traces)
    _save_analysis_entry(len(traces), old_config, new_config, recommendations)

    if on_update:
        changes = new_config.update_history[-1] if new_config.update_history else {}
        on_update({
            "type": "hill_climb_complete",
            "old_version": old_config.version,
            "new_version": new_config.version,
            "changes": changes,
        })

    logger.info(
        f"Hill climb complete: v{old_config.version} → v{new_config.version} "
        f"({len(traces)} traces analyzed)"
    )
    return new_config


async def run_analysis(traces: list[dict[str, Any]]) -> dict[str, Any]:
    from target_discovery.agents.analysis_agent import run_analysis as _run_analysis
    config = load_config()
    return await _run_analysis(traces, config)


async def apply_recommendations(
    recommendations: dict[str, Any],
    traces: list[dict[str, Any]],
) -> HarnessConfig:
    from target_discovery.agents.analysis_agent import apply_recommendations as _apply
    return await _apply(recommendations, traces)
