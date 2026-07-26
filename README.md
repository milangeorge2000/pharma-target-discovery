# Anomaly-Med: Pharmaceutical Supply Intelligence Platform

AI-native platform for autonomous monitoring and anomaly detection in pharmaceutical supply chains.

## Architecture

```
Prefect DAG (hourly) → FDA/NLM APIs → Normalize (RxCUI) → Neo4j + Qdrant → Anomaly Detection
```

## Quick Start

### 1. Start Infrastructure

```bash
scripts\start_infra.bat
```

This starts:
- **Neo4j** (Knowledge Graph) - http://localhost:7474
- **Qdrant** (Vector DB) - http://localhost:6333
- **PostgreSQL** (Metadata) - localhost:5432

### 2. Install Dependencies

```bash
pip install -e .
```

### 3. Configure Environment

```bash
copy .env.example .env
```

Edit `.env` with your API keys (optional for openFDA).

### 4. Run Ingestion Pipeline

```bash
python -m src.ingestion.flows.ingestion_flow
```

### 5. Deploy as Scheduled Service

```bash
python -m src.ingestion.flows.serve
```

## Data Sources (Phase 1)

- **openFDA**: Drug Shortages, Recalls, Warning Letters, NDC Directory
- **RxNorm**: Drug name normalization (RxCUI mapping)
- **DailyMed**: Drug labels for semantic embeddings

## Storage

- **Neo4j**: Knowledge graph (Drug → Manufacturer → Facility → Recall relationships)
- **Qdrant**: Vector embeddings for semantic search and anomaly detection

## Pipeline Flow

1. **Fetch**: Pull data from FDA APIs
2. **Transform**: Normalize and structure records
3. **Normalize**: Resolve RxCUI identifiers across sources
4. **Load**: Store in Neo4j (graph) and Qdrant (vectors)

## Next Phases

- **Phase 2**: Anomaly detection (PyOD, Ruptures)
- **Phase 3**: Multi-agent investigation (LangGraph)
- **Phase 4**: Dashboard and alerting

## Development

```bash
# Run tests
pytest tests/

# Lint
ruff check src/
```

## License

Private - Anomaly Medical Project
