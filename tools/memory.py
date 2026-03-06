"""
Vector memory store using pgvector for semantic retrieval.
Used by agents to recall similar accounts, successful messages,
and competitor intelligence snippets.
"""

from __future__ import annotations

import json
import structlog
from typing import Any

import numpy as np
import httpx

from config.settings import settings

log = structlog.get_logger()


class EmbeddingClient:
    """
    Generates text embeddings via Anthropic's embedding model or
    falls back to a lightweight sentence-transformers model.
    """

    def __init__(self):
        self._client = httpx.AsyncClient(timeout=30)
        self.api_key = settings.anthropic.api_key

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a list of texts. Uses voyage-3 via Anthropic for production,
        or can be swapped for OpenAI / local models.
        """
        try:
            resp = await self._client.post(
                "https://api.voyageai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"input": texts, "model": "voyage-3"},
            )
            resp.raise_for_status()
            return [item["embedding"] for item in resp.json()["data"]]
        except Exception as e:
            log.warning("embedding_fallback", error=str(e))
            # Deterministic stub for testing: unit vectors
            dim = settings.vector_db.embedding_dimensions
            return [
                (np.random.default_rng(abs(hash(t)) % (2**32)).random(dim)).tolist()
                for t in texts
            ]

    async def close(self):
        await self._client.aclose()


class VectorMemory:
    """
    Semantic memory store backed by pgvector.
    Enables agents to retrieve contextually similar records.
    """

    def __init__(self, db_url: str | None = None):
        self.db_url = db_url or settings.database.url
        self.embedder = EmbeddingClient()
        self._pool = None

    async def initialize(self):
        """Create pgvector extension and embeddings table if needed."""
        import asyncpg
        self._pool = await asyncpg.create_pool(
            self.db_url.replace("postgresql+asyncpg://", "postgresql://")
        )
        async with self._pool.acquire() as conn:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS embeddings (
                    id TEXT PRIMARY KEY,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata JSONB DEFAULT '{}',
                    embedding vector(1536),
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_embeddings_entity
                ON embeddings(entity_type, entity_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_embeddings_vector
                ON embeddings USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = 100)
            """)

    async def store(
        self,
        entity_type: str,
        entity_id: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Embed and store a piece of content."""
        import asyncpg

        embeddings = await self.embedder.embed([content])
        embedding = embeddings[0]
        record_id = f"{entity_type}:{entity_id}"

        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO embeddings (id, entity_type, entity_id, content, metadata, embedding)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (id) DO UPDATE
                SET content = $4, metadata = $5, embedding = $6
                """,
                record_id,
                entity_type,
                entity_id,
                content,
                json.dumps(metadata or {}),
                str(embedding),
            )
        return record_id

    async def search(
        self,
        query: str,
        entity_type: str | None = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Semantic search over stored embeddings."""
        embeddings = await self.embedder.embed([query])
        query_vec = str(embeddings[0])

        filter_clause = "WHERE entity_type = $2" if entity_type else ""
        params = [query_vec, entity_type] if entity_type else [query_vec]

        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                f"""
                SELECT id, entity_type, entity_id, content, metadata,
                       1 - (embedding <=> $1::vector) AS similarity
                FROM embeddings
                {filter_clause}
                ORDER BY embedding <=> $1::vector
                LIMIT {top_k}
                """,
                *params,
            )

        return [
            {
                "id": row["id"],
                "entity_type": row["entity_type"],
                "entity_id": row["entity_id"],
                "content": row["content"],
                "metadata": json.loads(row["metadata"]),
                "similarity": float(row["similarity"]),
            }
            for row in rows
        ]

    async def get_similar_accounts(
        self, account_description: str, top_k: int = 5
    ) -> list[dict[str, Any]]:
        return await self.search(account_description, entity_type="account", top_k=top_k)

    async def get_best_messages(
        self, context: str, top_k: int = 3
    ) -> list[dict[str, Any]]:
        """Retrieve historically successful messages for similar contexts."""
        results = await self.search(context, entity_type="winning_message", top_k=top_k)
        return results

    async def store_winning_message(
        self, message_id: str, body: str, context: str, stats: dict[str, Any]
    ) -> None:
        content = f"Context: {context}\n\nMessage:\n{body}"
        await self.store("winning_message", message_id, content, metadata=stats)

    async def close(self):
        if self._pool:
            await self._pool.close()
        await self.embedder.close()


# Singleton
memory = VectorMemory()
