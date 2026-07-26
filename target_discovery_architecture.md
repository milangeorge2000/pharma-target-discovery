# Target Discovery Agent — Architecture & Vision

## The Problem

Target discovery — identifying which proteins are causative in a disease and druggable — is the bottleneck in pharmaceutical R&D. It costs **$500M–1B and takes 3–5 years** per validated target. The core difficulty:

- **Data scale**: 3,000+ new PubMed papers/day, 50+ public databases, thousands of clinical trials
- **Integration complexity**: No single source has the full picture; targets require evidence across genetics, transcriptomics, proteomics, literature, trials, and drug databases
- **Human limitations**: A PhD scientist can read ~200–300 papers/year, query 2–3 databases manually, and produce 3–5 hypotheses per month
- **No compounding**: Each project starts fresh — institutional knowledge is lost, no systematic learning

## The Solution: 4-Loop Agent Architecture

We solve this with a **layered loop architecture** where each loop automates a different aspect of the problem, and the outermost loop makes the inner loops better over time.

### Architecture Overview

```
                        ┌─────────────────────────────────────┐
                        │         LOOP 4: HILL CLIMBING       │
                        │  (Analysis Agent → Harness Updates)  │
                        └────────────────┬────────────────────┘
                                         │
                         Updates config  │  (after N runs)
                                         ▼
┌────────────────────────────────────────────────────────────────────┐
│                     LOOP 3: EVENT-DRIVEN                           │
│                                                                     │
│  ┌──────────────┐    ┌──────────────────────────────────────────┐  │
│  │ TRIGGER      │───▶│  DEEP AGENTS SUPERVISOR                  │  │
│  │ SERVICE      │    │                                          │  │
│  │              │    │  ┌────────────────────────────────────┐  │  │
│  │ • Cron (6h)  │    │  │ PUBMED SUB-AGENT                  │  │  │
│  │ • Poll (new  │    │  │ • search_pubmed()                 │  │  │
│  │   data)      │    │  │ • fetch_abstract()                │  │  │
│  │ • Manual     │    │  │ • Context: isolated to PubMed     │  │  │
│  │ • API        │    │  └────────────────────────────────────┘  │  │
│  └──────────────┘    │                                          │  │
│                      │  ┌────────────────────────────────────┐  │  │
│                      │  │ OPEN TARGETS SUB-AGENT             │  │  │
│                      │  │ • query_target_disease()           │  │  │
│                      │  │ • get_target_info()                │  │  │
│                      │  │ • Context: isolated to OT data     │  │  │
│                      │  └────────────────────────────────────┘  │  │
│                      │                                          │  │
│                      │  ┌────────────────────────────────────┐  │  │
│                      │  │ CLINICAL TRIALS SUB-AGENT          │  │  │
│                      │  │ • search_trials()                  │  │  │
│                      │  │ • get_trial_details()              │  │  │
│                      │  │ • Context: isolated to CT.gov      │  │  │
│                      │  └────────────────────────────────────┘  │  │
│                      │                                          │  │
│                      │  ┌────────────────────────────────────┐  │  │
│                      │  │ DRUG REPURPOSING SUB-AGENT         │  │  │
│                      │  │ • search_drugcentral()             │  │  │
│                      │  │ • search_openfda()                 │  │  │
│                      │  │ • Context: isolated to drug DBs    │  │  │
│                      │  └────────────────────────────────────┘  │  │
│                      │                                          │  │
│                      │  Skills loaded:                          │  │
│                      │  • target_discovery.md (workflow)        │  │
│                      │  • evidence_scoring.md (rubric)          │  │
│                      │  • hypothesis_format.md (schema)         │  │
│                      └──────────────┬───────────────────────────┘  │
│                                     │                              │
│                                     ▼                              │
│                      ┌─────────────────────────────┐               │
│                      │  LOOP 2: VERIFICATION       │               │
│                      │  (Grader: rubric scoring)   │               │
│                      │  novelty × evidence ×       │               │
│                      │  druggability ≥ threshold?  │               │
│                      │  NO → retry with feedback   │               │
│                      │  YES → persist              │               │
│                      └──────────┬──────────────────┘               │
│                                 │                                  │
│                                 ▼                                  │
│                      ┌─────────────────────────────┐               │
│                      │  PERSISTENCE                 │               │
│                      │  • Neo4j: Target→Disease→    │               │
│                      │    Hypothesis→Evidence graph │               │
│                      │  • Trace Store: full agent   │               │
│                      │    trace per run             │               │
│                      │  • Qdrant: hypothesis        │               │
│                      │    embeddings (optional)     │               │
│                      └─────────────────────────────┘               │
└────────────────────────────────────────────────────────────────────┘
                                         │
                     Traces accumulate ──┘
                                         │
                                         ▼
┌────────────────────────────────────────────────────────────────────┐
│  LOOP 4: HILL CLIMBING (triggered after N traces)                  │
│                                                                     │
│  1. Load last N traces from trace store                            │
│  2. Analysis agent reviews:                                        │
│     • Retry patterns — which hypotheses needed most retries?       │
│     • Score drift — are novelty/evidence/druggability trending?     │
│     • Tool efficacy — which tools return useful results?           │
│     • False positives — common features of rejected hypotheses?    │
│  3. Produces structured recommendations:                           │
│     • prompt_additions: "Exclude already-suggested targets"        │
│     • rubric_weights: {novelty: 0.25, evidence: 0.45, ...}        │
│     • tool_priorities: {pubmed: 1.0, drugcentral: 0.3}            │
│     • grader_threshold: 0.55 (adjusted)                            │
│  4. Updates HarnessConfig → next Loop 3 run picks up changes       │
│                                                                     │
│  ▲ KEY MOVE: The return arrow reaches inside the agent loop        │
│    and rewrites its configuration directly.                         │
└────────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Trigger Service (`loops/trigger_service.py`)

**Purpose**: Detect "something changed" in public data sources and fire events.

| Trigger Type | Mechanism | When It Fires |
|-------------|-----------|---------------|
| **Cron** | asyncio sleep loop | Every N hours (default 6) |
| **Poll** | Checks PubMed for new PMIDs since last cursor | On each cron tick; only fires if new data |
| **Manual** | POST /api/trigger | On demand via UI or CLI |

The trigger service maintains **cursors** (last-seen PMID, trial count) per disease per source. It only fires when actual new data exists — not on every tick. This ensures the agent only runs when there's something new to discover.

**Why separate from the agent?** Triggers are infrastructure concerns (scheduling, webhooks, rate limiting). Mixing them with agent logic violates separation of concerns and makes the system harder to test, deploy, and scale.

### 2. Deep Agents Supervisor + Sub-Agents (`agents/build_supervisor.py`)

**Supervisor Agent**: A `create_deep_agent` with full tool access. Receives the discovery task, decomposes it, delegates to sub-agents, collects results, and synthesizes hypotheses.

**Sub-Agents**: Each is an isolated `create_deep_agent` with:
- **Isolated tools** — only the tools relevant to its domain
- **Isolated context** — cannot see other sub-agents' raw data
- **Specialized system prompt** — focused on a single task

The isolation is critical for context management. Without it, a PubMed sub-agent's 20 abstracts would pollute the drug repurposing agent's context window. With isolation, each sub-agent stays within its context budget, and only synthesized findings reach the supervisor.

| Sub-Agent | Tools | Context Budget | Output |
|-----------|-------|---------------|--------|
| PubMed | search_pubmed, fetch_abstract | ~5K tokens (abstracts only) | {gene, title, pmid, snippet} |
| Open Targets | query_target_disease, get_target_info | ~3K tokens (scores only) | {gene, score, evidence_types} |
| Clinical Trials | search_trials, get_trial_details | ~3K tokens (trials only) | {gene, nct_id, status, phase} |
| Drug Repurposing | search_drugcentral, search_openfda | ~2K tokens (drugs only) | {gene, drug, mechanism, status} |

### 3. MCP Server (`mcp_server.py`)

FastMCP server exposing 10 tools that wrap the same public APIs:

| Tool | API | Purpose |
|------|-----|---------|
| search_pubmed | NCBI E-utilities | Find papers linking genes to disease |
| fetch_abstract | NCBI E-utilities | Get full abstract text |
| query_target_disease | Open Targets GraphQL | Get quantitative target-disease scores |
| get_target_info | Open Targets GraphQL | Target details, tractability, known drugs |
| search_trials | ClinicalTrials.gov v2 | Find trials for condition + gene |
| get_trial_details | ClinicalTrials.gov v2 | Full trial protocol |
| search_drugcentral | DrugCentral REST | Find drugs targeting a protein |
| search_openfda | openFDA REST | FDA approval status |
| query_neo4j | Neo4j AuraDB | Read from knowledge graph |
| write_to_neo4j | Neo4j AuraDB | Write hypotheses to knowledge graph |

The MCP server is **stateless** — every call hits the live API and returns current data. This is what makes the event-driven loop valuable: the same tool returns different results over time because the underlying data changes.

### 4. Skills

Skills are reusable instruction modules loaded by the supervisor at runtime. They serve as **codified expertise** — the knowledge of how to do target discovery.

| Skill | Purpose | What the Hill Climbing Loop Updates |
|-------|---------|--------------------------------------|
| target_discovery.md | Workflow steps (1. Literature → 2. Validate → 3. Trials → 4. Drugs → 5. Synthesize) | Step order, inclusion criteria |
| evidence_scoring.md | Scoring rubric (GWAS=low, Mechanistic=high, Multi-omics=highest) | Weights, thresholds, new evidence types |
| hypothesis_format.md | Output JSON schema | New required fields, validation rules |

Skills are written in Markdown and loaded as text into the system prompt. This makes them human-readable and AI-editable — the hill climbing loop can rewrite them.

### 5. Grader (`agents/grader.py`)

The verification loop. Scores each hypothesis on 3 axes:

**Novelty (0-1):**
- +0.4 if no trials targeting this gene in this disease
- +0.3 if <5 PubMed papers linking gene to disease
- +0.1 if repurposing candidate exists (paradoxically novel in this context)

**Evidence Strength (0-1):**
- +0.15 per evidence type with score >0.5
- +0.2 if >=3 different data types support it
- +0.1 if recent publication (2025–2026)
- +0.15 if mechanistic evidence (in vitro/in vivo)
- +0.2 if genetic evidence (GWAS, Mendelian randomization)

**Druggability (0-1):**
- +0.4 if approved drug targets this protein
- +0.3 if target class is druggable (kinase, GPCR, ion channel, enzyme)
- +0.1 additional if score >0.5

**Final**: `weighted_average(novelty, evidence, druggability) >= threshold?`

### 6. Hill Climbing Loop (`loops/hill_climbing_loop.py`)

The analysis agent reviews past traces and produces improvement recommendations.

**Analysis Dimensions:**
1. **Retry Patterns**: Which hypothesis categories needed most retries? → Add specific instructions
2. **Score Drift**: Are scores trending down? → Adjust rubric weights
3. **Tool Efficacy**: Which tools waste tokens? → Remove or deprioritize
4. **False Positives**: Common features of failed hypotheses? → Update skills

**Example Update Sequence:**

```
Run 1-3: [novelty=0.8, evidence=0.3, druggability=0.7] → FAIL (total 0.58)
Run 4-6: [novelty=0.7, evidence=0.4, druggability=0.7] → FAIL (total 0.59)
Run 7-9: [novelty=0.6, evidence=0.5, druggability=0.7] → PASS (total 0.60)

Analysis: Evidence strength is the bottleneck. GWAS-only targets are failing.
Action: Update evidence_scoring.md → "GWAS-only evidence max 0.3. Require >1 data type."
Result: Run 10+ produce targets with multi-omic evidence, scores improve to 0.7+.
```

## Data Flow

### Single Discovery Run

```
1. TRIGGER: New PubMed paper on TGF-β signaling in IPF detected
2. EVENT: TriggerService fires TriggerEvent(disease="Pulmonary Fibrosis", context={new_pubmed: 1})
3. LOAD: EventDrivenLoop loads HarnessConfig v1.0.0
4. BUILD: Supervisor agent created with 4 sub-agents + skills
5. INVOKE: Supervisor.ainvoke("Discover novel targets for Pulmonary Fibrosis")
6. PLAN: Supervisor decomposes → delegates to sub-agents
7. PARALLEL:
   ├── PubMed Agent: searches "Pulmonary Fibrosis gene target mechanism" → finds 15 papers
   ├── Open Targets Agent: queries target-disease scores → 200 targets with scores
   ├── Trials Agent: checks ClinicalTrials.gov → 45 active trials, cross-references genes
   └── Drug Agent: for top targets, checks DrugCentral + OpenFDA for existing drugs
8. SYNTHESIZE: Supervisor cross-references findings:
   - Gene X in PubMed AND Open Targets score >0.5 AND no trials AND has drug → HIGH CONFIDENCE
   - Gene Y in PubMed only → MEDIUM CONFIDENCE
9. GENERATE: Supervisor produces structured hypothesis JSON
10. GRADE: Grader scores: novelty=0.85, evidence=0.72, druggability=0.90 → total=0.82 → PASS
11. PERSIST: Hypothesis → Neo4j (Target→Disease→Evidence graph)
12. TRACE: Full trace → trace_store/run_20260726_120000.json
```

### Hill Climb Cycle

```
1. TRIGGER: After 10 traces accumulated
2. LOAD: 10 traces + current HarnessConfig v1.0.1
3. ANALYZE: Analysis agent reviews patterns
4. RECOMMEND: {prompt_additions: [...], rubric_weights: {...}, ...}
5. UPDATE: harness_config.json → v1.0.2 with changes applied
6. LOG: Analysis history records what changed and why
7. NEXT RUN: EventDrivenLoop loads v1.0.2 → agent behaves differently → better hypotheses
```

## Context Management Strategy

This system uses a **layered context management approach**, considered best practice in 2026:

| Layer | Mechanism | What It Handles |
|-------|-----------|----------------|
| **1. Deep Agents built-in** | Filesystem offloading + summarization | Large tool results >20K tokens |
| **2. Sub-agent isolation** | Each sub-agent has separate context window | Prevents cross-contamination of raw data |
| **3. Knowledge graph filtering** | Cypher queries return only relevant triples | Only structured, filtered data enters context |
| **4. Agentic retrieval loop** | Agent critiques evidence before accepting it | Reduces noise from irrelevant results |
| **5. Public data as live API** | MCP tools are stateless queries to live APIs | Always current, never stale context |

The key insight: **the graph IS the noise filter**. Instead of dumping 20 raw PubMed abstracts into context, the supervisor queries Neo4j for `MATCH (t:Target)-[:ASSOCIATED_WITH]->(d:Disease) WHERE e.score > 0.3`. Only high-confidence structured triples enter the reasoning context.

## UI Dashboard

The FastAPI web UI (`ui/app.py`) provides:

- **Agent Stream**: Real-time WebSocket streaming of agent progress — status updates, sub-agent results, grader scores, retries
- **Controls**: Manual trigger, hill climb trigger, batch runs, start polling
- **Hypotheses List**: Previously discovered targets with scores
- **Learning History**: Timeline of hill climb updates — what changed, why, and the impact
- **Harness Config Viewer**: Current config with version history

## File Map

```
src/target_discovery/
├── __init__.py
├── run_poc.py                    # CLI entry point
├── schemas/models.py             # Hypothesis, Trace, HarnessConfig, TriggerEvent
├── config/
│   ├── settings.py               # Environment config (reads .env)
│   ├── harness_config.py         # Config load/save/update (Hill Climb target)
│   └── prompts.py                # System prompts for all agents
├── mcp_server.py                 # FastMCP: 10 pharma data tools
├── tools/
│   ├── pubmed_tools.py           # search_pubmed, fetch_abstract
│   ├── open_targets_tools.py     # query_target_disease, get_target_info
│   ├── clinical_trials_tools.py  # search_trials, get_trial_details
│   └── drug_tools.py             # search_drugcentral, search_openfda
├── agents/
│   ├── build_supervisor.py       # create_deep_agent with 4 sub-agents
│   ├── grader.py                 # Rubric-based hypothesis scoring
│   └── analysis_agent.py         # Trace analysis → config recommendations
├── loops/
│   ├── trigger_service.py        # Cron/poll/manual trigger sources
│   ├── event_driven_loop.py      # Loop 3: trigger → agent → grade → persist
│   └── hill_climbing_loop.py     # Loop 4: traces → analysis → config update
├── skills/
│   ├── target_discovery.md       # Workflow instructions
│   ├── evidence_scoring.md       # Scoring rubric
│   └── hypothesis_format.md      # Output schema
└── ui/
    ├── __init__.py
    └── app.py                    # FastAPI + WebSocket + tailwind/htmx
```
