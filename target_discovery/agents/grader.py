from __future__ import annotations

import json
import logging
import re
from typing import Any

from target_discovery.config.harness_config import HarnessConfig
from target_discovery.schemas.models import GraderScore

logger = logging.getLogger(__name__)


def extract_hypothesis(text: str) -> dict[str, Any] | None:
    json_match = re.search(r"\{[^{}]*\"target_gene\"[^{}]*\}", text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
    json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError:
            pass
    return None


def compute_novelty(hyp: dict[str, Any], config: HarnessConfig) -> float:
    score = 0.0
    evidence = hyp.get("evidence_package", [])
    trial_evidence = [e for e in evidence if e.get("type") == "trial_landscape"]
    lit_evidence = [e for e in evidence if e.get("type") == "literature"]

    has_no_trials = any(
        "no trials" in e.get("summary", "").lower() or "not found" in e.get("summary", "").lower()
        for e in trial_evidence
    )
    if has_no_trials:
        score += 0.4

    num_lit = len(lit_evidence)
    if num_lit < 5:
        score += 0.3
    elif num_lit < 10:
        score += 0.15

    repurposing = hyp.get("repurposing_candidates", [])
    if repurposing:
        score += 0.1

    return min(score, 1.0)


def compute_evidence_strength(hyp: dict[str, Any], config: HarnessConfig) -> float:
    score = 0.0
    evidence = hyp.get("evidence_package", [])
    data_types = set()

    for e in evidence:
        data_types.add(e.get("type", ""))
        e_score = e.get("score", 0)
        if e_score and e_score > 0.5:
            score += 0.15

    if len(data_types) >= 3:
        score += 0.2
    elif len(data_types) >= 2:
        score += 0.1

    has_recent = any(
        "2025" in e.get("summary", "") or "2026" in e.get("summary", "")
        for e in evidence
    )
    if has_recent:
        score += 0.1

    has_mechanistic = any(
        "mechanism" in e.get("type", "") or "in vitro" in e.get("summary", "").lower()
        for e in evidence
    )
    if has_mechanistic:
        score += 0.15

    has_genetic = any(
        "gwas" in e.get("summary", "").lower() or "genetic" in e.get("summary", "").lower()
        for e in evidence
    )
    if has_genetic:
        score += 0.2

    return min(score, 1.0)


def compute_druggability(hyp: dict[str, Any], config: HarnessConfig) -> float:
    score = 0.0
    repurposing = hyp.get("repurposing_candidates", [])

    if repurposing:
        for drug in repurposing:
            if drug.get("phase") == "Approved":
                score += 0.4
                break
        else:
            score += 0.2

    druggable_classes = {"kinase", "gpcr", "ion channel", "enzyme", "nuclear receptor", "protease"}
    text = str(hyp).lower()
    for cls in druggable_classes:
        if cls in text:
            score += 0.3
            break

    if score > 0.5:
        score += 0.1

    return min(score, 1.0)


def grade_hypothesis(
    hyp_data: dict[str, Any],
    config: HarnessConfig,
) -> GraderScore:
    novelty = compute_novelty(hyp_data, config)
    evidence_str = compute_evidence_strength(hyp_data, config)
    druggability = compute_druggability(hyp_data, config)

    weights = config.rubric_weights
    total = (
        novelty * weights.get("novelty", 0.33)
        + evidence_str * weights.get("evidence_strength", 0.34)
        + druggability * weights.get("druggability", 0.33)
    )

    passed = total >= config.grader_threshold
    feedback = None
    if not passed:
        weak_areas = []
        if novelty < 0.3:
            weak_areas.append(f"novelty too low ({novelty:.2f})")
        if evidence_str < 0.3:
            weak_areas.append(f"evidence strength too low ({evidence_str:.2f})")
        if druggability < 0.3:
            weak_areas.append(f"druggability too low ({druggability:.2f})")
        if novelty < 0.5 and evidence_str < 0.5:
            weak_areas.append("both novelty and evidence are weak — try finding targets with mechanistic validation and no existing trials")
        feedback = "Improve: " + "; ".join(weak_areas) if weak_areas else f"Total {total:.2f} < threshold {config.grader_threshold}"

    return GraderScore(
        novelty=round(novelty, 2),
        evidence_strength=round(evidence_str, 2),
        druggability=round(druggability, 2),
        total=round(total, 2),
        passed=passed,
        feedback=feedback,
    )


async def grade_agent_output(
    output_text: str,
    config: HarnessConfig,
) -> tuple[GraderScore, dict[str, Any] | None]:
    hyp_data = extract_hypothesis(output_text)
    if not hyp_data:
        return GraderScore(
            novelty=0, evidence_strength=0, druggability=0, total=0,
            passed=False, feedback="Could not extract valid hypothesis JSON from output"
        ), None

    score = grade_hypothesis(hyp_data, config)
    return score, hyp_data
