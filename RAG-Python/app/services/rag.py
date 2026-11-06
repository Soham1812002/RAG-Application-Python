"""LangChain RAG engine managing retrieval, prompts, LLM generation, constraints, and streaming."""

import json
import logging
from collections.abc import AsyncIterator

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_ollama import ChatOllama

from app.core.config import settings
from app.models.chat import MessageRole
from app.schemas.chat import RetrievedChunk
from app.services.chat import ChatService
from app.services.compaction import HistoryCompactor
from app.services.firewall import (
    PromptFirewall,
    TokenBudgetExceededError,
)
from app.services.reranker import LLMReranker, NoopReranker, Reranker

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a helpful, accurate, and concise AI assistant.
Answer the user's question primarily using the provided context chunks from knowledge documents.
If the context does not contain enough information to answer the question, state honestly
that you do not know based on the provided documents.
Keep your answer clear, well-structured, and factual.

--- CONTEXT CHUNKS ---
{context}
--- END CONTEXT ---
"""

NO_CONTEXT_MESSAGE = (
    "I could not find any relevant information in your uploaded documents "
    "to answer this question. Please upload relevant files or ask a related question."
)


def format_context_chunks(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved vector chunks into a structured context string for the prompt."""
    if not chunks:
        return "No relevant context documents found."

    formatted_parts: list[str] = []
    for idx, chunk in enumerate(chunks, 1):
        source_title = chunk.document_title
        score = f"{chunk.similarity_score:.2f}"
        part = f"[Source {idx}: {source_title} (Relevance: {score})]\n{chunk.content.strip()}"
        formatted_parts.append(part)

    return "\n\n".join(formatted_parts)


class RagService:
    """Coordinates context retrieval, prompt construction, and LangChain LLM execution."""

    def __init__(
        self,
        chat_service: ChatService,
        llm: BaseChatModel | None = None,
        reranker: Reranker | None = None,
        compactor: HistoryCompactor | None = None,
    ) -> None:
        self._chat_service = chat_service
        self._llm = llm or ChatOllama(
            base_url=settings.ollama_base_url,
            model=settings.ollama_llm_model,
            temperature=0.2,
        )
        if reranker is not None:
            self._reranker = reranker
        elif settings.rag_reranker_enabled:
            self._reranker = LLMReranker(
                self._llm,
                max_candidates=settings.rag_reranker_max_candidates,
                max_chunk_chars=settings.rag_reranker_max_chunk_chars,
            )
        else:
            self._reranker = NoopReranker()
        self._compactor = compactor or HistoryCompactor(
            self._llm,
            enabled=settings.history_compaction_enabled,
            token_threshold=settings.history_compaction_token_threshold,
            keep_last=settings.history_compaction_keep_last,
        )

        self._prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                MessagesPlaceholder(variable_name="history"),
                ("human", "{question}"),
            ]
        )
        self._chain = self._prompt | self._llm | StrOutputParser()

    async def stream_rag_response(
        self,
        session_id: int,
        question: str,
        top_k: int | None = None,
        max_tokens: int | None = None,
        response_style: str = "normal",
        include_context: bool = False,
    ) -> AsyncIterator[str]:
        """Stream RAG response as Server-Sent Events (SSE) with firewall & budget constraints."""
        effective_top_k = top_k or settings.rag_top_k
        # 1. Inspect prompt through PromptFirewall
        clean_question = PromptFirewall.inspect(question)
        logger.info(
            "RAG stream request received",
            extra={
                "session_id": session_id,
                "prompt_length": len(clean_question),
                "top_k": effective_top_k,
                "response_style": response_style,
                "event": "rag_request",
            },
        )

        # 2. Enforce Token Budget
        consumed_tokens = await self._chat_service.check_token_budget(
            session_id,
            max_budget=settings.session_max_tokens_budget,
        )
        if consumed_tokens >= settings.session_max_tokens_budget:
            logger.warning(
                "Session token budget exhausted",
                extra={
                    "session_id": session_id,
                    "consumed_tokens": consumed_tokens,
                    "budget": settings.session_max_tokens_budget,
                    "event": "budget_exceeded",
                },
            )
            msg = f"Session token budget ({settings.session_max_tokens_budget}) has been exhausted."
            raise TokenBudgetExceededError(msg)

        # 3. Retrieve a larger candidate pool with similarity threshold filtering
        raw_chunks = await self._chat_service.retrieve_context_chunks(
            query=clean_question,
            top_k=max(effective_top_k, settings.rag_candidate_pool),
            candidate_pool=max(settings.rag_candidate_pool, effective_top_k),
        )

        # Filter out chunks below minimum similarity threshold
        filtered_chunks = [
            c for c in raw_chunks if c.similarity_score >= settings.rag_min_similarity_threshold
        ]

        # 4. Save user message to persistent history immediately
        await self._chat_service.add_message(
            session_id=session_id,
            role=MessageRole.USER,
            content=clean_question,
        )

        # 5. Circuit Breaker: If no chunks match similarity threshold, bypass LLM entirely!
        if not filtered_chunks:
            logger.info(
                "Circuit breaker triggered: no chunks above similarity threshold",
                extra={
                    "session_id": session_id,
                    "threshold": settings.rag_min_similarity_threshold,
                    "raw_chunks_found": len(raw_chunks),
                    "event": "circuit_breaker",
                },
            )
            context_data = {"sources": [], "circuit_breaker_triggered": True}
            yield f"event: context\ndata: {json.dumps(context_data)}\n\n"

            # Stream canned message directly (saving 100% LLM tokens)
            yield f"event: token\ndata: {json.dumps({'token': NO_CONTEXT_MESSAGE})}\n\n"

            assistant_msg = await self._chat_service.add_message(
                session_id=session_id,
                role=MessageRole.ASSISTANT,
                content=NO_CONTEXT_MESSAGE,
            )
            done_payload = json.dumps(
                {
                    "message_id": assistant_msg.id,
                    "session_id": session_id,
                    "content": NO_CONTEXT_MESSAGE,
                }
            )
            yield f"event: done\ndata: {done_payload}\n\n"
            return

        # 6. Rerank the filtered candidate pool down to the final context size.
        retrieved_chunks = await self._reranker.rerank(
            clean_question,
            filtered_chunks,
            effective_top_k,
        )

        # 7. Yield context event with sources used
        context_str = format_context_chunks(retrieved_chunks)
        context_data: dict[str, object] = {
            "sources": [
                {
                    "chunk_id": c.chunk_id,
                    "document_id": c.document_id,
                    "title": c.document_title,
                    "similarity": c.similarity_score,
                    "rerank_score": c.rerank_score,
                }
                for c in retrieved_chunks
            ]
        }
        if include_context:
            context_data["context"] = context_str
        logger.info(
            "Context retrieved for RAG generation",
            extra={
                "session_id": session_id,
                "candidates_retrieved": len(filtered_chunks),
                "chunks_used": len(retrieved_chunks),
                "top_similarity": retrieved_chunks[0].similarity_score if retrieved_chunks else 0,
                "top_rerank_score": retrieved_chunks[0].rerank_score if retrieved_chunks else None,
                "event": "context_retrieved",
            },
        )
        yield f"event: context\ndata: {json.dumps(context_data)}\n\n"

        # 8. Retrieve the most recent history and drop the question we already
        # pass separately, then compact only what is injected into the prompt.
        history: list[BaseMessage] = await self._chat_service.get_langchain_history(
            session_id=session_id,
            limit=settings.history_max_messages,
        )
        if (
            history
            and isinstance(history[-1], HumanMessage)
            and str(history[-1].content) == clean_question
        ):
            history = history[:-1]
        history = await self._compactor.compact(history)

        # 9. Determine safe max tokens limit
        effective_max_tokens = PromptFirewall.determine_max_tokens(max_tokens, response_style)
        logger.info(
            "Starting LLM generation",
            extra={
                "session_id": session_id,
                "model": settings.ollama_llm_model,
                "max_tokens": effective_max_tokens,
                "response_style": response_style,
                "history_messages": len(history),
                "event": "llm_generation_start",
            },
        )

        # 10. Stream LLM tokens
        full_response_parts: list[str] = []
        token_count = 0
        try:
            async for token in self._chain.astream(
                {
                    "context": context_str,
                    "history": history,
                    "question": clean_question,
                }
            ):
                if token:
                    full_response_parts.append(str(token))
                    token_count += 1
                    token_payload = json.dumps({"token": str(token)})
                    yield f"event: token\ndata: {token_payload}\n\n"

                    # Enforce token limit clamp
                    if token_count >= effective_max_tokens:
                        logger.info(
                            "Token cap reached, halting generation",
                            extra={
                                "session_id": session_id,
                                "tokens_generated": token_count,
                                "cap": effective_max_tokens,
                                "event": "token_cap_hit",
                            },
                        )
                        break
        except Exception as exc:
            logger.error(
                "LLM generation error",
                exc_info=True,
                extra={"session_id": session_id, "event": "llm_error", "error": str(exc)},
            )
            error_payload = json.dumps({"error": f"LLM generation error: {exc}"})
            yield f"event: error\ndata: {error_payload}\n\n"
            return

        # 10. Persist assistant message in DB upon complete streaming
        full_answer = "".join(full_response_parts).strip()
        assistant_msg = await self._chat_service.add_message(
            session_id=session_id,
            role=MessageRole.ASSISTANT,
            content=full_answer,
        )

        # 11. Final done event with saved message ID
        done_payload = json.dumps(
            {
                "message_id": assistant_msg.id,
                "session_id": session_id,
                "content": full_answer,
            }
        )
        yield f"event: done\ndata: {done_payload}\n\n"
