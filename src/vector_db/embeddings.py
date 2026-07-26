from __future__ import annotations

import logging
from typing import Any

from sentence_transformers import SentenceTransformer

from config.settings import settings

logger = logging.getLogger(__name__)

_model: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    global _model
    if _model is None:
        logger.info(f"Loading embedding model: {settings.embedding_model}")
        _model = SentenceTransformer(settings.embedding_model)
        logger.info("Embedding model loaded")
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    model = get_embedding_model()
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return embeddings.tolist()


def embed_text(text: str) -> list[float]:
    return embed_texts([text])[0]


def prepare_recall_for_embedding(recall: dict[str, Any]) -> str:
    parts = []
    if recall.get("reason"):
        parts.append(f"Reason: {recall['reason']}")
    if recall.get("recalling_firm"):
        parts.append(f"Firm: {recall['recalling_firm']}")
    if recall.get("recall_class"):
        parts.append(f"Class: {recall['recall_class']}")
    if recall.get("distribution"):
        parts.append(f"Distribution: {recall['distribution']}")
    if recall.get("generic_names"):
        parts.append(f"Drugs: {', '.join(recall['generic_names'][:3])}")
    return " | ".join(parts)


def prepare_shortage_for_embedding(shortage: dict[str, Any]) -> str:
    parts = []
    if shortage.get("drug_name"):
        parts.append(f"Drug: {shortage['drug_name']}")
    if shortage.get("company"):
        parts.append(f"Company: {shortage['company']}")
    if shortage.get("shortage_reason"):
        parts.append(f"Reason: {shortage['shortage_reason']}")
    if shortage.get("status"):
        parts.append(f"Status: {shortage['status']}")
    return " | ".join(parts)


def prepare_warning_letter_for_embedding(wl: dict[str, Any]) -> str:
    parts = []
    if wl.get("title"):
        parts.append(f"Title: {wl['title']}")
    if wl.get("company"):
        parts.append(f"Company: {wl['company']}")
    return " | ".join(parts)
