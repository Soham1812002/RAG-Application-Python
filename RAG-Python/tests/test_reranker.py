"""Tests for the dependency-free LLM reranker."""

from app.schemas.chat import RetrievedChunk
from app.services.reranker import LLMReranker
from tests.fakes import StubChatModel


def _chunk(chunk_id: int, content: str, similarity: float) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        document_id=1,
        document_title="Doc",
        content=content,
        similarity_score=similarity,
    )


async def test_reranker_reorders_by_llm_scores() -> None:
    llm = StubChatModel(
        responses=['[{"id": 1, "score": 1}, {"id": 2, "score": 9}, {"id": 3, "score": 5}]']
    )
    reranker = LLMReranker(llm, max_candidates=10)
    chunks = [_chunk(1, "alpha", 0.9), _chunk(2, "beta", 0.8), _chunk(3, "gamma", 0.7)]

    result = await reranker.rerank("question", chunks, top_n=2)

    assert [chunk.chunk_id for chunk in result] == [2, 3]
    assert [chunk.rerank_score for chunk in result] == [0.9, 0.5]
    assert llm.calls == 1


async def test_reranker_falls_back_to_vector_order_on_invalid_json() -> None:
    llm = StubChatModel(responses=["not json at all"])
    reranker = LLMReranker(llm)
    chunks = [_chunk(1, "alpha", 0.9), _chunk(2, "beta", 0.8)]

    result = await reranker.rerank("question", chunks, top_n=2)

    assert [chunk.chunk_id for chunk in result] == [1, 2]
    assert all(chunk.rerank_score is None for chunk in result)


async def test_reranker_falls_back_on_partial_scores() -> None:
    llm = StubChatModel(responses=['[{"id": 1, "score": 10}]'])
    reranker = LLMReranker(llm)
    chunks = [_chunk(1, "alpha", 0.9), _chunk(2, "beta", 0.8)]

    result = await reranker.rerank("question", chunks, top_n=1)

    assert [chunk.chunk_id for chunk in result] == [1]


async def test_reranker_falls_back_when_provider_fails() -> None:
    llm = StubChatModel(raise_on_call=True)
    reranker = LLMReranker(llm)
    chunks = [_chunk(1, "alpha", 0.9), _chunk(2, "beta", 0.8)]

    result = await reranker.rerank("question", chunks, top_n=1)

    assert [chunk.chunk_id for chunk in result] == [1]


async def test_reranker_skips_call_for_single_candidate() -> None:
    llm = StubChatModel(responses=["should not be used"])
    reranker = LLMReranker(llm)
    chunks = [_chunk(1, "alpha", 0.9)]

    result = await reranker.rerank("question", chunks, top_n=4)

    assert [chunk.chunk_id for chunk in result] == [1]
    assert llm.calls == 0
