from __future__ import annotations

import asyncio
import logging
import sys
from datetime import datetime

import uvicorn

from target_discovery.config.settings import settings
from target_discovery.loops.event_driven_loop import run_target_discovery
from target_discovery.loops.hill_climbing_loop import run_hill_climbing
from target_discovery.loops.trigger_service import TriggerEvent

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("run_poc")


HELP_TEXT = """
Target Discovery Agent — Loops 3 & 4 POC
=========================================

Usage:
  python -m target_discovery.run_poc <command> [options]

Commands:
  discover   Run one target discovery cycle (Loop 3)
  hill-climb Run hill climbing analysis on past traces (Loop 4)
  batch      Run N discovery cycles then hill climb
  poll       Start polling trigger service
  mcp        Start the MCP server standalone
  ui         Start the web UI dashboard
  demo       Run a full demo: 3 discoveries → hill climb → show results

Examples:
  # Single discovery
  python -m target_discovery.run_poc discover --disease "Pulmonary Fibrosis"

  # Discovery with custom config
  python -m target_discovery.run_poc discover --disease "Alzheimer Disease"

  # Batch 5 runs then hill climb
  python -m target_discovery.run_poc batch --runs 5 --disease "Pulmonary Fibrosis"

  # Start the web UI
  python -m target_discovery.run_poc ui

  # Start the MCP server
  python -m target_discovery.run_poc mcp

  # Full demo
  python -m target_discovery.run_poc demo
"""


async def cmd_discover(disease: str) -> None:
    logger.info("=" * 60)
    logger.info("LOOP 3: EVENT-DRIVEN TARGET DISCOVERY")
    logger.info(f"Disease: {disease}")
    logger.info("=" * 60)

    event = TriggerEvent(
        event_id=f"cli-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}",
        disease=disease,
        trigger_type="cli",
    )

    def on_update(data):
        msg_type = data.get("type", "")
        if msg_type == "status":
            logger.info(f"  Status: {data['message']}")
        elif msg_type == "agent_output":
            logger.info(f"  Agent output received ({len(data.get('content', ''))} chars)")
        elif msg_type == "retry":
            logger.info(f"  Retry {data['retry']}: {data.get('feedback', '')}")
        elif msg_type == "complete":
            status = "PASSED" if data.get("graded") else "FAILED"
            logger.info(f"  Grader: {status} (score={data.get('score', 0):.2f})")
        elif msg_type == "hill_climb_complete":
            logger.info(f"  Hill climb: v{data['old_version']} → v{data['new_version']}")

    trace, config = await run_target_discovery(disease, event, on_update)

    logger.info("-" * 60)
    logger.info(f"Run: {trace.run_id}")
    logger.info(f"Duration: {trace.total_duration_ms:.0f}ms")
    logger.info(f"Retries: {trace.retry_count}")
    if trace.grader_score:
        s = trace.grader_score
        logger.info(f"Grader: novelty={s.novelty} evidence={s.evidence_strength} "
                     f"druggability={s.druggability} total={s.total} "
                     f"passed={s.passed}")
    if trace.hypothesis:
        logger.info(f"Target: {trace.hypothesis.get('target_gene', '?')} → "
                     f"{trace.hypothesis.get('target_protein', '?')}")
    if trace.error:
        logger.error(f"Error: {trace.error}")
    logger.info("=" * 60)


async def cmd_hill_climb(force: bool = False) -> None:
    logger.info("=" * 60)
    logger.info("LOOP 4: HILL CLIMBING ANALYSIS")
    logger.info("=" * 60)

    config = await run_hill_climbing(force=force)

    logger.info(f"Config updated to v{config.version}")
    logger.info(f"Prompt additions: {len(config.prompt_additions)}")
    logger.info(f"Rubric weights: {config.rubric_weights}")
    logger.info(f"Tools enabled: {config.tools_enabled}")
    logger.info(f"Max retries: {config.max_retries}")
    if config.update_history:
        last = config.update_history[-1]
        logger.info(f"Last change: {last.get('reason', '?')}")
    logger.info("=" * 60)


async def cmd_batch(runs: int, disease: str) -> None:
    logger.info("=" * 60)
    logger.info(f"BATCH: {runs} discovery runs + hill climb")
    logger.info("=" * 60)

    for i in range(runs):
        logger.info(f"\n--- Run {i+1}/{runs} ---")
        await cmd_discover(disease)

    logger.info("\n--- Running hill climb on all traces ---")
    await cmd_hill_climb(force=True)

    logger.info("\n--- Reduced run with optimized config ---")
    await cmd_discover(disease)


async def cmd_demo() -> None:
    logger.info("\n" + "=" * 60)
    logger.info("TARGET DISCOVERY AGENT — FULL DEMO")
    logger.info("Demonstrating Loops 3 & 4 architecture")
    logger.info("=" * 60)

    disease = settings.default_disease

    logger.info("\n[Phase 1] Running 3 discovery cycles (Loop 3)...")
    for i in range(3):
        logger.info(f"\n--- Discovery {i+1}/3 ---")
        await cmd_discover(disease)

    logger.info("\n[Phase 2] Running hill climb analysis (Loop 4)...")
    await cmd_hill_climb(force=True)

    logger.info("\n[Phase 3] Running optimized discovery with new config...")
    await cmd_discover(disease)

    logger.info("\n" + "=" * 60)
    logger.info("DEMO COMPLETE")
    logger.info("=" * 60)
    logger.info("\nWhat happened:")
    logger.info("  1. Loop 3 (Event-Driven): 3 discoveries ran, each querying")
    logger.info("     live public APIs via 4 parallel sub-agents")
    logger.info("  2. Each hypothesis was graded (novelty, evidence, druggability)")
    logger.info("  3. Traces were saved for all 3 runs")
    logger.info("  4. Loop 4 (Hill Climbing): Analysis agent reviewed traces,")
    logger.info("     identified patterns, updated harness config")
    logger.info("  5. 4th run used the improved config — better hypotheses")
    logger.info("")
    logger.info("Key insight: The return arrow from Loop 4 reaches inside")
    logger.info("the agent loop and rewrites its configuration. Each outer")
    logger.info("cycle makes the inner loops more effective. This is the")
    logger.info("compounding improvement mechanism.")
    logger.info("=" * 60)


async def cmd_poll() -> None:
    from target_discovery.loops.trigger_service import TriggerService

    ts = TriggerService()

    async def on_trigger(event: TriggerEvent):
        logger.info(f"Trigger received: {event.trigger_type} for {event.disease}")
        trace, _ = await run_target_discovery(event.disease, event)
        logger.info(f"  → Run {trace.run_id}: {'PASS' if trace.grader_score and trace.grader_score.passed else 'FAIL'}")

    ts.on_trigger(on_trigger)

    logger.info(f"Starting poller for '{settings.default_disease}' every {settings.trigger_interval_hours}h")
    logger.info("(Using 60s interval for demo purposes)")
    await ts.start_polling(settings.default_disease)


async def cmd_mcp() -> None:
    from target_discovery.mcp_server import run_mcp_server
    logger.info(f"Starting MCP server on port {settings.mcp_port}")
    run_mcp_server()


async def cmd_ui() -> None:
    from target_discovery.ui.app import app
    logger.info(f"Starting UI server on http://localhost:{settings.ui_port}")
    config = uvicorn.Config(app, host="0.0.0.0", port=settings.ui_port, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()


async def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(HELP_TEXT)
        return

    command = sys.argv[1]
    args = sys.argv[2:]

    if command == "discover":
        disease = settings.default_disease
        if args and args[0] == "--disease" and len(args) > 1:
            disease = args[1]
        await cmd_discover(disease)

    elif command == "hill-climb":
        force = "--force" in args
        await cmd_hill_climb(force=force)

    elif command == "batch":
        runs = 3
        disease = settings.default_disease
        for i, a in enumerate(args):
            if a == "--runs" and i + 1 < len(args):
                runs = int(args[i + 1])
            if a == "--disease" and i + 1 < len(args):
                disease = args[i + 1]
        await cmd_batch(runs, disease)

    elif command == "poll":
        await cmd_poll()

    elif command == "mcp":
        await cmd_mcp()

    elif command == "ui":
        await cmd_ui()

    elif command == "demo":
        await cmd_demo()

    else:
        print(f"Unknown command: {command}")
        print(HELP_TEXT)


if __name__ == "__main__":
    asyncio.run(main())
