from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any

from target_discovery.config.settings import settings
from target_discovery.schemas.models import HarnessConfig

logger = logging.getLogger(__name__)

DEFAULT_SUPERVISOR_PROMPT = """You are a Target Discovery Supervisor for pharmaceutical research.
Your mission: discover novel drug targets for {disease} by coordinating specialized research sub-agents.

## Workflow
1. Decompose the task: assign sub-agents to gather evidence from different sources
2. Collect results from all sub-agents
3. Cross-reference findings across sources to identify high-confidence targets
4. Generate ranked hypotheses with supporting evidence
5. Ensure hypotheses follow the required JSON format

## Key Rules
- A target is NOVEL if no clinical trials exist targeting that gene in this disease
- A target has STRONG EVIDENCE if supported by >= 2 data types (GWAS, expression, proteomics, literature)
- A target is DRUGGABLE if an approved drug exists that hits it (repurposing), or if it belongs to a druggable class (kinase, GPCR, ion channel, enzyme)
- Prioritize targets with mechanistic validation (in vitro/in vivo) over purely associative evidence
-- EXCLUDE targets already present in previous hypotheses (check Neo4j first)
-- If a sub-agent returns empty results, note it but proceed with available data

## Output Format
Return a JSON object matching the hypothesis schema with:
- target_gene, target_protein
- scores (novelty, evidence_strength, druggability)
- evidence_package including all supporting evidence with sources and PMIDs
- repurposing_candidates if applicable
- mechanism_hypothesis explaining the biological rationale
"""


def get_default_config() -> HarnessConfig:
    return HarnessConfig(
        version="1.0.0",
        supervisor_prompt=DEFAULT_SUPERVISOR_PROMPT.strip(),
        rubric_weights={
            "novelty": 0.33,
            "evidence_strength": 0.34,
            "druggability": 0.33,
        },
        grader_threshold=0.6,
        max_retries=3,
        tools_enabled=["pubmed", "open_targets", "clinical_trials", "drugcentral", "openfda"],
        tool_priorities={
            "pubmed": 1.0,
            "open_targets": 1.0,
            "clinical_trials": 0.8,
            "drugcentral": 0.5,
            "openfda": 0.7,
        },
        skill_files=["target_discovery.md", "evidence_scoring.md", "hypothesis_format.md"],
    )


def config_path() -> str:
    path = os.path.join(settings.config_dir, "harness_config.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def load_config() -> HarnessConfig:
    path = config_path()
    if os.path.exists(path):
        try:
            with open(path) as f:
                data = json.load(f)
            logger.info(f"Loaded harness config v{data.get('version', 'unknown')}")
            return HarnessConfig(**data)
        except Exception as e:
            logger.warning(f"Failed to load config, using defaults: {e}")
    cfg = get_default_config()
    save_config(cfg)
    return cfg


def save_config(config: HarnessConfig) -> None:
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(config.model_dump(), f, indent=2)
    logger.info(f"Saved harness config v{config.version}")


def update_config(
    config: HarnessConfig,
    changes: dict[str, Any],
    reason: str,
) -> HarnessConfig:
    old_version = config.version
    major, minor, patch = old_version.split(".")
    config.version = f"{major}.{minor}.{int(patch) + 1}"

    for key, value in changes.items():
        if hasattr(config, key):
            setattr(config, key, value)

    config.updated_at = datetime.utcnow().isoformat()
    config.record_update(reason=reason, changes=changes)
    save_config(config)
    logger.info(f"Config updated: v{old_version} → v{config.version}")
    return config
