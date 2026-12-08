"""Tests for EmbeddingCache and PromptResponseCache."""

import time

from app.schemas.chat import RetrievedChunk
from app.services.cache import EmbeddingCache, PromptResponseCache


def _sample_chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=1,
        document_id=1,
        document_title="HR Policy",
        content="Employees receive 20 days of annual leave.",
        similarity_score=0.92,
    )


def test_embedding_cache_hit_and_normalization() -> None:
    cache = EmbeddingCache(max_entries=10, ttl_seconds=60)
    cache.set("nomic-embed-text", "  What is   leave policy? ", [0.1, 0.2, 0.3])

    hit = cache.get("nomic-embed-text", "what is leave policy?")
    assert hit == [0.1, 0.2, 0.3]
    assert cache.get("other-model", "what is leave policy?") is None


def test_embedding_cache_eviction_and_ttl(monkeypatch) -> None:
    now = 100.0
    monkeypatch.setattr(time, "monotonic", lambda: now)

    cache = EmbeddingCache(max_entries=2, ttl_seconds=10)
    cache.set("m", "q1", [1.0])
    cache.set("m", "q2", [2.0])
    cache.set("m", "q3", [3.0])  # evicts q1

    assert cache.get("m", "q1") is None
    assert cache.get("m", "q2") == [2.0]

    now = 115.0  # past TTL
    assert cache.get("m", "q2") is None


def test_prompt_cache_exact_and_semantic_hit() -> None:
    cache = PromptResponseCache(max_entries=10, ttl_seconds=60, semantic_threshold=0.96)
    chunk = _sample_chunk()
    cache.set(
        query="What is the leave policy?",
        query_embedding=[1.0, 0.0, 0.0],
        response_text="Employees receive 20 days of annual leave.",
        sources=[chunk],
        response_style="normal",
        reasoning_effort="medium",
    )

    # Exact hit
    exact = cache.get(
        query="  what is the leave policy? ",
        query_embedding=[1.0, 0.0, 0.0],
        response_style="normal",
        reasoning_effort="medium",
    )
    assert exact is not None
    assert exact.response_text == "Employees receive 20 days of annual leave."

    # Semantic hit (>= 0.96 cosine similarity)
    semantic = cache.get(
        query="Tell me about annual leave rules",
        query_embedding=[0.99, 0.1, 0.0],
        response_style="normal",
        reasoning_effort="medium",
    )
    assert semantic is not None
    assert semantic.response_text == "Employees receive 20 days of annual leave."

    # Miss when reasoning_effort differs
    miss = cache.get(
        query="What is the leave policy?",
        query_embedding=[1.0, 0.0, 0.0],
        response_style="normal",
        reasoning_effort="high",
    )
    assert miss is None


def test_prompt_cache_invalidation() -> None:
    cache = PromptResponseCache(max_entries=10, ttl_seconds=60)
    cache.set(
        query="What is the leave policy?",
        query_embedding=[1.0, 0.0],
        response_text="20 days",
        sources=[],
        response_style="normal",
        reasoning_effort="medium",
    )
    assert (
        cache.get(
            query="What is the leave policy?",
            query_embedding=[1.0, 0.0],
            response_style="normal",
            reasoning_effort="medium",
        )
        is not None
    )

    cache.invalidate()
    assert (
        cache.get(
            query="What is the leave policy?",
            query_embedding=[1.0, 0.0],
            response_style="normal",
            reasoning_effort="medium",
        )
        is None
    )
