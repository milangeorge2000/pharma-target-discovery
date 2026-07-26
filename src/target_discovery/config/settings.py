from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass
class TargetDiscoverySettings:
    groq_api_key: str = field(
        default_factory=lambda: os.getenv("GROQ_API_KEY", "")
    )
    groq_model: str = field(
        default_factory=lambda: os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    )
    neo4j_uri: str = field(
        default_factory=lambda: os.getenv("NEO4J_URI", "bolt://localhost:7687")
    )
    neo4j_user: str = field(
        default_factory=lambda: os.getenv("NEO4J_USERNAME", "")
    )
    neo4j_password: str = field(
        default_factory=lambda: os.getenv("NEO4J_PASSWORD", "")
    )
    neo4j_database: str = field(
        default_factory=lambda: os.getenv("NEO4J_DATABASE", "neo4j")
    )
    qdrant_url: str = field(
        default_factory=lambda: os.getenv("QDRANT_URL", "http://localhost:6333")
    )
    qdrant_api_key: str = field(
        default_factory=lambda: os.getenv("QDRANT_API_KEY", "")
    )
    cohere_api_key: str = field(
        default_factory=lambda: os.getenv("COHERE_API_KEY", "")
    )
    trace_dir: str = field(
        default_factory=lambda: os.getenv("TRACE_DIR", "data/traces")
    )
    config_dir: str = field(
        default_factory=lambda: os.getenv("CONFIG_DIR", "data/config")
    )
    max_traces_for_analysis: int = int(os.getenv("MAX_TRACES_FOR_ANALYSIS", "10"))
    trigger_interval_hours: int = int(os.getenv("TRIGGER_INTERVAL_HOURS", "6"))
    default_disease: str = os.getenv("DEFAULT_DISEASE", "Pulmonary Fibrosis")
    mcp_port: int = int(os.getenv("MCP_PORT", "8100"))
    ui_port: int = int(os.getenv("UI_PORT", "8200"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")


settings = TargetDiscoverySettings()
