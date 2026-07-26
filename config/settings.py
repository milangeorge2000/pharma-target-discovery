from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "anomaly_med_dev"

    qdrant_url: str = "http://localhost:6333"
    postgres_dsn: str = "postgresql://anomaly:anomaly_med_dev@localhost:5432/anomaly_med"

    openfda_api_key: str = ""
    patentsview_api_key: str = ""
    tavily_api_key: str = ""

    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024

    ingestion_batch_size: int = 100
    anomaly_contamination: float = 0.05
    log_level: str = "INFO"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
