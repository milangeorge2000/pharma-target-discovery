from __future__ import annotations

import json
import logging
from typing import Any

from langchain_groq import ChatGroq

from target_discovery.config.harness_config import (
    HarnessConfig,
    load_config,
    update_config,
)
from target_discovery.config.prompts import ANALYSIS_AGENT_PROMPT
from target_discovery.config.settings import settings

logger = logging.getLogger(__name__)


def summarize_traces(traces: list[dict[str, Any]]) -> str:
    summary_lines = []
    for t in traces:
        run_id = t.get("run_id", "?")
        disease = t.get("disease", "?")
        retries = t.get("retry_count", 0)
        passed = t.get("grader_score", {}).get("passed", False) if t.get("grader_score") else "N/A"
        scores = t.get("grader_score", {})
        sub_results = t.get("sub_agent_results", [])
        genes_found = set()
        for sr in sub_results:
            genes_found.update(sr.get("genes_found", []))
        errors = [sr.get("error") for sr in sub_results if sr.get("error")]
        summary_lines.append(
            f"Run {run_id} | disease={disease} | retries={retries} | "
            f"passed={passed} | scores={scores} | "
            f"genes_found={list(genes_found)} | "
            f"errors={errors if errors else 'none'}"
        )
    return "\n".join(summary_lines)


async def run_analysis(
    traces: list[dict[str, Any]],
    current_config: HarnessConfig,
) -> dict[str, Any]:
    if not settings.groq_api_key:
        logger.warning("No GROQ_API_KEY set, skipping analysis")
        return {"analysis_summary": "No LLM available for analysis"}

    llm = ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        temperature=0.2,
        max_tokens=2000,
    )

    prompt = ANALYSIS_AGENT_PROMPT.replace(
        "{traces_summary}", summarize_traces(traces)
    ).replace(
        "{current_config}", json.dumps(current_config.model_dump(), indent=2)
    )

    logger.info(f"Running analysis on {len(traces)} traces with config v{current_config.version}")
    response = await llm.ainvoke(prompt)
    content = response.content if hasattr(response, "content") else str(response)

    try:
        import re
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(1))
        json_match = re.search(r"\{[^{}]*\"analysis_summary\"[^{}]*\}", content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        logger.warning("Could not parse analysis output as JSON, using raw content")
        return {"analysis_summary": content[:500]}
    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse analysis JSON: {e}")
        return {"analysis_summary": content[:500]}


async def apply_recommendations(
    recommendations: dict[str, Any],
    traces: list[dict[str, Any]],
) -> HarnessConfig:
    config = load_config()
    changes: dict[str, Any] = {}
    reasons: list[str] = []

    if recommendations.get("prompt_additions"):
        current_additions = set(config.prompt_additions)
        new_additions = [a for a in recommendations["prompt_additions"] if a not in current_additions]
        if new_additions:
            changes["prompt_additions"] = config.prompt_additions + new_additions
            reasons.append(f"Added {len(new_additions)} prompt instructions")

    if recommendations.get("rubric_weight_changes"):
        validated = {}
        for k, v in recommendations["rubric_weight_changes"].items():
            if k in config.rubric_weights and 0 <= v <= 1:
                validated[k] = v
        if validated:
            total = sum(validated.values())
            validated = {k: v / total for k, v in validated.items()}
            changes["rubric_weights"] = validated
            reasons.append("Updated rubric weights from trace analysis")

    if recommendations.get("grader_threshold_change"):
        val = float(recommendations["grader_threshold_change"])
        if 0 <= val <= 1:
            changes["grader_threshold"] = val
            reasons.append(f"Adjusted grader threshold to {val}")

    if recommendations.get("max_retries_change"):
        val = int(recommendations["max_retries_change"])
        if 1 <= val <= 10:
            changes["max_retries"] = val
            reasons.append(f"Adjusted max retries to {val}")

    if recommendations.get("tools_to_remove"):
        current_tools = set(config.tools_enabled)
        for t in recommendations["tools_to_remove"]:
            current_tools.discard(t)
        if current_tools != set(config.tools_enabled):
            changes["tools_enabled"] = list(current_tools)
            reasons.append(f"Removed tools: {recommendations['tools_to_remove']}")

    if recommendations.get("tool_priority_changes"):
        merged = dict(config.tool_priorities)
        merged.update(recommendations["tool_priority_changes"])
        changes["tool_priorities"] = merged
        reasons.append("Updated tool priorities")

    if not changes:
        logger.info("Analysis produced no configuration changes")
        return config

    reason_str = "; ".join(reasons)
    config = update_config(config, changes, reason=reason_str)
    logger.info(f"Harness updated: {reason_str}")
    return config


async def hill_climb(traces: list[dict[str, Any]]) -> HarnessConfig:
    config = load_config()
    recommendations = await run_analysis(traces, config)
    updated_config = await apply_recommendations(recommendations, traces)
    return updated_config
