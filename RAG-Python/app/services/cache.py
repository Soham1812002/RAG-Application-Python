"""In-memory LRU + TTL caches for query embeddings and RAG prompt responses."""

import math
import time
from collections import OrderedDict
from dataclasses import dataclass

from app.core.config import settings
from app.schemas.chat import RetrievedChunk


def _normalize_query(text: str) -> str:
    """Normalize whitespace and casing for exact-match cache keys."""
    return " ".join(text.strip().lower().split())


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two embedding vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


@dataclass
class _EmbeddingEntry:
    embedding: list[float]
    expires_at: float


@dataclass
class CachedPromptResult:
    """Cached RAG response payload and metadata."""

    query_embedding: list[float] | None
    response_text: str
    sources: list[RetrievedChunk]
    response_style: str
    reasoning_effort: str
    corpus_version: int
    expires_at: float


class EmbeddingCache:
    """Bounded LRU + TTL cache for normalized query embeddings."""

    def __init__(self, max_entries: int = 500, ttl_seconds: int = 3600) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._store: OrderedDict[tuple[str, str], _EmbeddingEntry] = OrderedDict()

    def get(self, model: str, query: str) -> list[float] | None:
        key = (model, _normalize_query(query))
        entry = self._store.get(key)
        if entry is None:
            return None
        if time.monotonic() > entry.expires_at:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return list(entry.embedding)

    def set(self, model: str, query: str, embedding: list[float]) -> None:
        if self._max_entries <= 0 or self._ttl_seconds <= 0:
            return
        key = (model, _normalize_query(query))
        self._store[key] = _EmbeddingEntry(
            embedding=list(embedding),
            expires_at=time.monotonic() + self._ttl_seconds,
        )
        self._store.move_to_end(key)
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)

    def clear(self) -> None:
        self._store.clear()


class PromptResponseCache:
    """Bounded LRU + TTL cache with exact-match, semantic-match, and corpus invalidation."""

    def __init__(
        self,
        max_entries: int = 500,
        ttl_seconds: int = 3600,
        semantic_threshold: float = 0.96,
    ) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._semantic_threshold = semantic_threshold
        self._corpus_version = 0
        self._store: OrderedDict[tuple[str, str, str, int], CachedPromptResult] = OrderedDict()

    @property
    def corpus_version(self) -> int:
        return self._corpus_version

    def invalidate(self) -> None:
        """Invalidate all cached responses (e.g., when documents are added or deleted)."""
        self._corpus_version += 1
        self._store.clear()

    def get(
        self,
        *,
        query: str,
        query_embedding: list[float] | None,
        response_style: str,
        reasoning_effort: str,
    ) -> CachedPromptResult | None:
        now = time.monotonic()
        norm_q = _normalize_query(query)
        exact_key = (norm_q, response_style, reasoning_effort, self._corpus_version)

        # 1. Exact match lookup
        entry = self._store.get(exact_key)
        if entry is not None:
            if now <= entry.expires_at:
                self._store.move_to_end(exact_key)
                return entry
            del self._store[exact_key]

        # 2. Semantic match lookup (if query_embedding is available)
        if query_embedding is None:
            return None

        best_key: tuple[str, str, str, int] | None = None
        best_entry: CachedPromptResult | None = None
        best_sim = self._semantic_threshold

        expired_keys: list[tuple[str, str, str, int]] = []
        for key, candidate in self._store.items():
            if now > candidate.expires_at:
                expired_keys.append(key)
                continue
            if (
                candidate.corpus_version != self._corpus_version
                or candidate.response_style != response_style
                or candidate.reasoning_effort != reasoning_effort
                or candidate.query_embedding is None
            ):
                continue
            sim = _cosine_similarity(query_embedding, candidate.query_embedding)
            if sim >= best_sim:
                best_sim = sim
                best_key = key
                best_entry = candidate

        for key in expired_keys:
            del self._store[key]

        if best_key is not None and best_entry is not None:
            self._store.move_to_end(best_key)
            return best_entry

        return None

    def set(
        self,
        *,
        query: str,
        query_embedding: list[float] | None,
        response_text: str,
        sources: list[RetrievedChunk],
        response_style: str,
        reasoning_effort: str,
    ) -> None:
        if self._max_entries <= 0 or self._ttl_seconds <= 0:
            return
        key = (_normalize_query(query), response_style, reasoning_effort, self._corpus_version)
        self._store[key] = CachedPromptResult(
            query_embedding=list(query_embedding) if query_embedding is not None else None,
            response_text=response_text,
            sources=list(sources),
            response_style=response_style,
            reasoning_effort=reasoning_effort,
            corpus_version=self._corpus_version,
            expires_at=time.monotonic() + self._ttl_seconds,
        )
        self._store.move_to_end(key)
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)


embedding_cache = EmbeddingCache(
    max_entries=settings.prompt_cache_max_entries,
    ttl_seconds=settings.prompt_cache_ttl_seconds,
)

prompt_cache = PromptResponseCache(
    max_entries=settings.prompt_cache_max_entries,
    ttl_seconds=settings.prompt_cache_ttl_seconds,
    semantic_threshold=settings.prompt_cache_semantic_threshold,
)
