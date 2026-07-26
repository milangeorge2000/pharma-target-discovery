from __future__ import annotations

import json
import logging
import os
import time
import uuid
from datetime import datetime
from typing import Any

from target_discovery.agents.build_supervisor import build_supervisor_agent
from target_discovery.agents.grader import grade_agent_output
from target_discovery.config.harness_config import HarnessConfig, load_config
from target_discovery.config.settings import settings
from target_discovery.loops.trigger_service import TriggerEvent
from target_discovery.schemas.models import (
    GraderScore,
    Trace,
)

logger = logging.getLogger(__name__)


def _trace_path(run_id: str) -> str:
    path = os.path.join(settings.trace_dir, f"{run_id}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def _load_traces(limit: int = 50) -> list[dict[str, Any]]:
    trace_dir = settings.trace_dir
    if not os.path.exists(trace_dir):
        return []
    files = sorted(
        [f for f in os.listdir(trace_dir) if f.endswith(".json")],
        reverse=True,
    )[:limit]
    traces = []
    for f in files:
        try:
            with open(os.path.join(trace_dir, f)) as fp:
                traces.append(json.load(fp))
        except Exception as e:
            logger.warning(f"Failed to load trace {f}: {e}")
    return traces


async def run_target_discovery(
    disease: str,
    trigger_event: TriggerEvent | None = None,
    on_update: Any = None,
) -> tuple[Trace, HarnessConfig]:
    run_id = f"run-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
    config = load_config()
    start_time = time.time()

    logger.info(f"[{run_id}] Starting target discovery for '{disease}' v{config.version}")

    trace = Trace(
        run_id=run_id,
        timestamp=datetime.utcnow().isoformat(),
        disease=disease,
        trigger_type=trigger_event.trigger_type if trigger_event else "manual",
        trigger_context=trigger_event.context if trigger_event else {},
        harness_config_version=config.version,
        sub_agent_results=[],
        total_duration_ms=0,
    )

    try:
        if on_update:
            on_update({"type": "status", "message": f"Building supervisor agent for {disease}..."})

        agent = build_supervisor_agent(disease, config)

        if on_update:
            on_update({"type": "status", "message": "Invoking agent with sub-agents..."})

        retry_count = 0
        hypothesis_data = None
        grader_score = None

        while retry_count <= config.max_retries:
            try:
                result = agent.invoke({"messages": f"Discover novel drug targets for {disease}"})
                output = result["messages"][-1].content if "messages" in result else str(result)

                if on_update:
                    on_update({
                        "type": "agent_output",
                        "content": output[:2000],
                        "retry": retry_count,
                    })

                grader_score, hypothesis_data = await grade_agent_output(output, config)

                if grader_score.passed:
                    logger.info(f"[{run_id}] Hypothesis passed grader: {grader_score.total:.2f}")
                    break

                retry_count += 1
                if retry_count <= config.max_retries:
                    logger.info(
                        f"[{run_id}] Retry {retry_count}/{config.max_retries}: {grader_score.feedback}"
                    )
                    if on_update:
                        on_update({
                            "type": "retry",
                            "retry": retry_count,
                            "feedback": grader_score.feedback,
                        })
            except Exception as e:
                logger.error(f"[{run_id}] Agent invocation failed: {e}")
                trace.error = str(e)
                break

        trace.retry_count = retry_count
        if grader_score:
            trace.grader_score = grader_score
        if hypothesis_data:
            trace.hypothesis = hypothesis_data

        if on_update:
            on_update({
                "type": "complete",
                "graded": grader_score.passed if grader_score else False,
                "score": grader_score.total if grader_score else 0,
            })

        if hypothesis_data and grader_score:
            await _persist_hypothesis(disease, hypothesis_data, grader_score, run_id)

    except Exception as e:
        logger.error(f"[{run_id}] Fatal error: {e}")
        trace.error = str(e)

    trace.total_duration_ms = (time.time() - start_time) * 1000
    _save_trace(trace, run_id)

    logger.info(
        f"[{run_id}] Completed in {trace.total_duration_ms:.0f}ms | "
        f"retries={trace.retry_count} | passed={trace.grader_score.passed if trace.grader_score else 'N/A'}"
    )

    return trace, config


def _save_trace(trace: Trace, run_id: str) -> None:
    path = _trace_path(run_id)
    with open(path, "w") as f:
        json.dump(trace.model_dump(), f, indent=2, default=str)
    logger.debug(f"Trace saved: {path}")


async def _persist_hypothesis(
    disease: str,
    hyp_data: dict[str, Any],
    grader: GraderScore,
    run_id: str,
) -> None:
    try:
        from neo4j import AsyncGraphDatabase
        driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        target_gene = hyp_data.get("target_gene", "UNKNOWN")
        confidence = hyp_data.get("confidence", grader.total)

        async with driver.session(database=settings.neo4j_database) as session:
            await session.run(
                """
                MERGE (d:Disease {name: $disease})
                ON CREATE SET d.created_at = datetime()
                """,
                disease=disease,
            )
            await session.run(
                """
                MERGE (t:Target {gene: $gene})
                ON CREATE SET t.created_at = datetime()
                ON MATCH SET t.updated_at = datetime()
                """,
                gene=target_gene,
            )
            await session.run(
                """
                MATCH (d:Disease {name: $disease})
                MATCH (t:Target {gene: $gene})
                MERGE (t)-[r:ASSOCIATED_WITH {source: 'target_discovery_agent'}]->(d)
                SET r.confidence = $confidence,
                    r.novelty = $novelty,
                    r.evidence_strength = $evidence,
                    r.druggability = $druggability,
                    r.run_id = $run_id,
                    r.updated_at = datetime()
                """,
                disease=disease,
                gene=target_gene,
                confidence=float(confidence),
                novelty=grader.novelty,
                evidence=grader.evidence_strength,
                druggability=grader.druggability,
                run_id=run_id,
            )

            for ev in hyp_data.get("evidence_package", []):
                ev_type = ev.get("type", "literature")
                await session.run(
                    """
                    MATCH (t:Target {gene: $gene})
                    MATCH (d:Disease {name: $disease})
                    MERGE (e:Evidence {pmid: $pmid, source: $source})
                    ON CREATE SET e.type = $ev_type,
                        e.summary = $summary,
                        e.created_at = datetime()
                    MERGE (t)-[:SUPPORTED_BY]->(e)
                    MERGE (e)-[:FOR]->(d)
                    """,
                    gene=target_gene,
                    disease=disease,
                    pmid=ev.get("pmid", ""),
                    source=ev.get("source", ""),
                    ev_type=ev_type,
                    summary=ev.get("summary", "")[:500],
                )

        await driver.close()
        logger.info(f"Persisted hypothesis for {target_gene} → {disease}")
    except Exception as e:
        logger.warning(f"Failed to persist to Neo4j (non-fatal): {e}")
