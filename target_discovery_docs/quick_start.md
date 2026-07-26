# Quick Start

## Prerequisites

- Python 3.11+
- API keys from `pharma-supply-intel/.env` (Groq, Neo4j AuraDB, Qdrant Cloud)
- Internet connection (all APIs are public)

## Setup

```bash
# 1. Copy environment from pharma-supply-intel
cp E:\pharma-supply-intel\.env .env

# 2. Install dependencies
pip install -e ".[dev]"

# 3. Install deepagents (required separately for now)
pip install deepagents langchain-groq langchain-core fastmcp fastapi uvicorn websockets

# 4. Verify setup
python -m src.target_discovery.run_poc --help
```

## Commands

### Run a Single Discovery (Loop 3)

```bash
python -m src.target_discovery.run_poc discover --disease "Pulmonary Fibrosis"
```

This:
1. Builds the Deep Agents supervisor with 4 sub-agents
2. Queries PubMed, Open Targets, ClinicalTrials.gov, DrugCentral
3. Synthesizes a hypothesis
4. Grades it on novelty, evidence, druggability
5. Persists to Neo4j
6. Saves a trace

### Run Hill Climbing (Loop 4)

```bash
python -m src.target_discovery.run_poc hill-climb --force
```

This:
1. Loads past traces from trace store
2. Analysis agent reviews patterns
3. Updates HarnessConfig
4. Saves change history

### Batch + Hill Climb

```bash
python -m src.target_discovery.run_poc batch --runs 3 --disease "Pulmonary Fibrosis"
```

Runs 3 discoveries then runs hill climb. Best way to see the full cycle.

### Full Demo

```bash
python -m src.target_discovery.run_poc demo
```

### Start the Web UI

```bash
python -m src.target_discovery.run_poc ui
```

Open http://localhost:8200

### Start the MCP Server

```bash
python -m src.target_discovery.run_poc mcp
```

The MCP server exposes 10 tools on port 8100. Connect any MCP client.

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GROQ_API_KEY` | Yes | — | Groq LLM access (llama-3.3-70b) |
| `NEO4J_URI` | Yes | bolt://localhost:7687 | Neo4j connection |
| `NEO4J_USERNAME` | Yes | — | Neo4j username |
| `NEO4J_PASSWORD` | Yes | — | Neo4j password |
| `NEO4J_DATABASE` | No | neo4j | Database name |
| `TRACE_DIR` | No | data/traces | Where traces are stored |
| `CONFIG_DIR` | No | data/config | Where harness config is stored |
| `DEFAULT_DISEASE` | No | Pulmonary Fibrosis | Default disease to target |
| `TRIGGER_INTERVAL_HOURS` | No | 6 | How often to poll |
| `MCP_PORT` | No | 8100 | MCP server port |
| `UI_PORT` | No | 8200 | UI server port |

## Project Structure

```
E:\anomaly-med\
├── src/target_discovery/          # ← Target discovery POC
│   ├── config/                    # Settings, harness config, prompts
│   ├── schemas/                   # Pydantic models
│   ├── tools/                     # Public API wrappers
│   ├── agents/                    # Deep Agents supervisor, grader, analysis agent
│   ├── loops/                     # Trigger service, event-driven loop, hill climbing loop
│   ├── skills/                    # Reusable instruction modules
│   ├── ui/                        # FastAPI + WebSocket dashboard
│   ├── mcp_server.py              # FastMCP server (10 tools)
│   └── run_poc.py                 # CLI entry point
├── docs/
│   ├── target_discovery_architecture.md  # Full architecture doc
│   └── quick_start.md             # This file
├── .env                           # API keys (copy from pharma-supply-intel)
└── pyproject.toml                 # Dependencies
```
