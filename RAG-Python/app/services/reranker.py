"""Dependency-free LLM reranker for retrieved document chunks.

A cross-encoder reranker would add a heavyweight dependency and a second model
runtime.  Instead this module asks the already-configured chat model for a
listwise relevance score per candidate, which keeps the dependency surface flat
while still scoring question/passage pairs jointly.  Any parsing or provider
failure falls back to the original vector order so reranking can never make the
pipeline less available.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Protocol

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage

from app.schemas.chat import RetrievedChunk

logger = logging.getLogger(__name__)

RERANK_PROMPT = """You are a retrieval reranker for a question-answering system.
Score how useful each numbered passage is for answering the question.

Question:
{question}

Passages:
{passages}

Rules:
- A score of 10 means the passage directly and completely answers the question.
- A score of 0 means the passage is unrelated, is only navigation, or cannot help.
- Judge the passage content, not its position in the list.
- Return exactly one JSON array and nothing else. Every passage must appear once:
[{{"id": 1, "score": 0}}, {{"id": 2, "score": 0}}]
"""


class Reranker(Protocol):
    """Interface for reranking retrieved chunks against the user question."""

    async def rerank(
        self,
        question: str,
        chunks: list[RetrievedChunk],
        top_n: int,
    ) -> list[RetrievedChunk]: ...


class NoopReranker:
    """Pass-through reranker used when reranking is disabled."""

    async def rerank(
        self,
        question: str,
        chunks: list[RetrievedChunk],
        top_n: int,
    ) -> list[RetrievedChunk]:
        return chunks[:top_n]


class LLMReranker:
    """Listwise LLM reranker that reorders a candidate pool before generation."""

    def __init__(
        self,
        llm: BaseChatModel,
        *,
        max_candidates: int = 20,
        max_chunk_chars: int = 1200,
    ) -> None:
        self._llm = llm
        self._max_candidates = max_candidates
        self._max_chunk_chars = max_chunk_chars

    async def rerank(
        self,
        question: str,
        chunks: list[RetrievedChunk],
        top_n: int,
    ) -> list[RetrievedChunk]:
        candidates = chunks[: self._max_candidates]
        if len(candidates) < 2 or top_n <= 0:
            return candidates[:top_n]

        passages = "\n\n".join(
            f"[{index}] {chunk.content.strip()[: self._max_chunk_chars]}"
            for index, chunk in enumerate(candidates, 1)
        )
        prompt = RERANK_PROMPT.format(question=question, passages=passages)

        try:
            response = await self._llm.ainvoke([HumanMessage(content=prompt)])
            scores = _parse_scores(_message_text(response.content), len(candidates))
        except Exception as exc:
            logger.warning(
                "Reranker failed, keeping vector order",
                extra={"event": "rerank_failed", "error": str(exc)},
            )
            return candidates[:top_n]

        if scores is None:
            logger.warning(
                "Reranker returned unusable scores, keeping vector order",
                extra={"event": "rerank_unparsed", "candidates": len(candidates)},
            )
            return candidates[:top_n]

        ranked = sorted(
            enumerate(candidates),
            key=lambda pair: (-scores[pair[0]], pair[0]),
        )
        reranked = [
            chunk.model_copy(update={"rerank_score": round(scores[index] / 10.0, 4)})
            for index, chunk in ranked[:top_n]
        ]
        logger.info(
            "Reranked retrieval candidates",
            extra={
                "event": "rerank_completed",
                "candidates": len(candidates),
                "returned": len(reranked),
                "top_rerank_score": reranked[0].rerank_score if reranked else None,
            },
        )
        return reranked


def _message_text(content: str | list[str | dict[str, object]]) -> str:
    """Flatten a LangChain message payload into plain text."""
    if isinstance(content, str):
        return content
    return " ".join(str(part) for part in content)


def _parse_scores(raw: str, candidate_count: int) -> list[float] | None:
    """Parse a listwise score response, returning scores in candidate order."""
    match = re.search(r"\[.*\]", raw, re.DOTALL)
    if not match:
        return None
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, list):
        return None

    by_id: dict[int, float] = {}
    for item in payload:
        if not isinstance(item, dict):
            return None
        raw_id = item.get("id", item.get("index"))
        raw_score = item.get("score", item.get("relevance"))
        try:
            candidate_id = int(raw_id)
            score = float(raw_score)
        except (TypeError, ValueError):
            return None
        if not 1 <= candidate_id <= candidate_count:
            return None
        by_id[candidate_id] = max(0.0, min(10.0, score))

    if len(by_id) != candidate_count:
        return None
    return [by_id[index] for index in range(1, candidate_count + 1)]
