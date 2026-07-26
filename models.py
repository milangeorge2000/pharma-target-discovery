from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class HypothesisStatus(str, Enum):
    hypothesis = "hypothesis"
    validated = "validated"
    rejected = "rejected"
    needs_human = "needs_human"
    deployed = "deployed"


class EvidenceType(str, Enum):
    literature = "literature"
    target_disease = "target_disease"
    trial_landscape = "trial_landscape"
    drug_repurposing = "drug_repurposing"
    mechanistic = "mechanistic"


class ToolCall(BaseModel):
    tool: str
    input: dict[str, Any]
    output_summary: str
    duration_ms: float
    success: bool
    token_count: int | None = None


class SubAgentResult(BaseModel):
    name: str
    tools_called: list[ToolCall]
    genes_found: list[str]
    findings: list[dict[str, Any]]
    duration_ms: float


class Evidence(BaseModel):
    type: EvidenceType
    source: str
    pmid: str | None = None
    score: float | None = None
    summary: str
    url: str | None = None


class Hypothesis(BaseModel):
    id: str
    disease: str
    target_gene: str
    target_protein: str
    confidence: float = Field(ge=0, le=1)
    novelty_score: float = Field(ge=0, le=1)
    evidence_strength: float = Field(ge=0, le=1)
    druggability_score: float = Field(ge=0, le=1)
    status: HypothesisStatus = HypothesisStatus.hypothesis
    evidence_package: list[Evidence]
    repurposing_candidates: list[dict[str, Any]] = Field(default_factory=list)
    mechanism_hypothesis: str
    novelty_rationale: str
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str | None = None
    source_trace_id: str | None = None


class GraderScore(BaseModel):
    novelty: float = Field(ge=0, le=1)
    evidence_strength: float = Field(ge=0, le=1)
    druggability: float = Field(ge=0, le=1)
    total: float = Field(ge=0, le=1)
    passed: bool
    feedback: str | None = None


class Trace(BaseModel):
    run_id: str
    timestamp: str
    disease: str
    trigger_type: str
    trigger_context: dict[str, Any] = Field(default_factory=dict)
    harness_config_version: str
    sub_agent_results: list[SubAgentResult]
    hypothesis: Hypothesis | None = None
    grader_score: GraderScore | None = None
    retry_count: int = 0
    total_duration_ms: float
    tokens_used: int = 0
    error: str | None = None


class TriggerEvent(BaseModel):
    event_id: str
    disease: str
    trigger_type: str
    context: dict[str, Any] = Field(default_factory=dict)
    detected_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class HarnessConfig(BaseModel):
    version: str = "1.0.0"
    supervisor_prompt: str = ""
    rubric_weights: dict[str, float] = Field(
        default_factory=lambda: {
            "novelty": 0.33,
            "evidence_strength": 0.34,
            "druggability": 0.33,
        }
    )
    grader_threshold: float = 0.6
    max_retries: int = 3
    tools_enabled: list[str] = Field(
        default_factory=lambda: [
            "pubmed", "open_targets", "clinical_trials", "drugcentral", "openfda"
        ]
    )
    tool_priorities: dict[str, float] = Field(
        default_factory=lambda: {
            "pubmed": 1.0,
            "open_targets": 1.0,
            "clinical_trials": 0.8,
            "drugcentral": 0.5,
            "openfda": 0.7,
        }
    )
    skill_files: list[str] = Field(
        default_factory=lambda: [
            "target_discovery.md",
            "evidence_scoring.md",
            "hypothesis_format.md",
        ]
    )
    prompt_additions: list[str] = Field(default_factory=list)
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    update_history: list[dict[str, Any]] = Field(default_factory=list)

    def has_changed_since(self, version: str) -> bool:
        return self.version != version

    def record_update(self, reason: str, changes: dict[str, Any]) -> None:
        self.update_history.append({
            "timestamp": datetime.utcnow().isoformat(),
            "reason": reason,
            "changes": changes,
            "new_version": self.version,
        })
