from __future__ import annotations

import logging
import uuid
from typing import Any

from qdrant_client import AsyncQdrantClient, models

from config.settings import settings

logger = logging.getLogger(__name__)

COLLECTIONS = {
    "drug_documents": {
        "description": "Drug labels, recall notices, warning letters",
        "vector_size": settings.embedding_dim,
    },
    "supply_events": {
        "description": "Supply chain events with embeddings",
        "vector_size": settings.embedding_dim,
    },
    "facility_profiles": {
        "description": "Facility compliance profiles",
        "vector_size": settings.embedding_dim,
    },
}


class VectorStore:
    def __init__(self):
        self._client = AsyncQdrantClient(url=settings.qdrant_url)

    async def init_collections(self):
        existing = await self._client.get_collections()
        existing_names = {c.name for c in existing.collections}

        for name, config in COLLECTIONS.items():
            if name not in existing_names:
                await self._client.create_collection(
                    collection_name=name,
                    vectors_config=models.VectorParams(
                        size=config["vector_size"],
                        distance=models.Distance.COSINE,
                    ),
                )
                logger.info(f"Created collection: {name}")
            else:
                logger.info(f"Collection already exists: {name}")

    async def upsert_document(
        self,
        collection: str,
        embedding: list[float],
        payload: dict[str, Any],
        point_id: str | None = None,
    ) -> str:
        pid = point_id or str(uuid.uuid4())
        await self._client.upsert(
            collection_name=collection,
            points=[
                models.PointStruct(
                    id=pid,
                    vector=embedding,
                    payload=payload,
                )
            ],
        )
        return pid

    async def upsert_documents_batch(
        self,
        collection: str,
        embeddings: list[list[float]],
        payloads: list[dict[str, Any]],
        point_ids: list[str] | None = None,
    ) -> list[str]:
        if not point_ids:
            point_ids = [str(uuid.uuid4()) for _ in embeddings]

        points = [
            models.PointStruct(id=pid, vector=emb, payload=payload)
            for pid, emb, payload in zip(point_ids, embeddings, payloads)
        ]

        await self._client.upsert(collection_name=collection, points=points)
        return point_ids

    async def search(
        self,
        collection: str,
        query_embedding: list[float],
        limit: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        query_filter = None
        if filters:
            conditions = []
            for key, value in filters.items():
                conditions.append(
                    models.FieldCondition(key=key, match=models.MatchValue(value=value))
                )
            query_filter = models.Filter(must=conditions)

        results = await self._client.search(
            collection_name=collection,
            query_vector=query_embedding,
            limit=limit,
            query_filter=query_filter,
        )

        return [
            {
                "id": str(r.id),
                "score": r.score,
                "payload": r.payload,
            }
            for r in results
        ]

    async def get_collection_info(self, collection: str) -> dict[str, Any]:
        info = await self._client.get_collection(collection_name=collection)
        return {
            "points_count": info.points_count,
            "vectors_count": info.vectors_count,
            "status": info.status,
        }

    async def delete_point(self, collection: str, point_id: str) -> None:
        await self._client.delete(
            collection_name=collection,
            points_selector=models.PointIdsList(points=[point_id]),
        )

    async def scroll_all(
        self,
        collection: str,
        limit: int = 1000,
        with_vectors: bool = True,
    ) -> list[dict[str, Any]]:
        results = []
        offset = None
        while True:
            batch, offset = await self._client.scroll(
                collection_name=collection,
                limit=100,
                offset=offset,
                with_vectors=with_vectors,
            )
            results.extend(batch)
            if offset is None or len(results) >= limit:
                break
        return results[:limit]

    async def close(self):
        await self._client.close()
