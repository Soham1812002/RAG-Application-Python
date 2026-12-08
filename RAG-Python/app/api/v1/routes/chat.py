"""FastAPI endpoints for conversational RAG chat and SSE streaming."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse

from app.api.deps import get_chat_service, get_rag_service
from app.core.config import settings
from app.schemas.chat import (
    ChatMessageCreate,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionRead,
)
from app.services.chat import ChatService
from app.services.firewall import PromptFirewall, rate_limiter
from app.services.rag import RagService

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post(
    "/sessions",
    response_model=ChatSessionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new chat conversation thread",
)
async def create_chat_session(
    payload: ChatSessionCreate,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ChatSessionRead:
    return await service.create_session(title=payload.title)


@router.get(
    "/sessions",
    response_model=list[ChatSessionRead],
    summary="List past chat sessions",
)
async def list_chat_sessions(
    service: Annotated[ChatService, Depends(get_chat_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ChatSessionRead]:
    return await service.list_sessions(limit=limit, offset=offset)


@router.get(
    "/sessions/{session_id}",
    response_model=ChatSessionDetail,
    summary="Fetch chat session details and message history",
)
async def get_chat_session(
    session_id: int,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ChatSessionDetail:
    session_detail = await service.get_session_detail(session_id)
    if not session_detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session {session_id} not found",
        )
    return session_detail


@router.post(
    "/sessions/{session_id}/stream",
    summary="Stream RAG tokens in real time (Server-Sent Events) with Firewall & Budgeting",
    response_class=StreamingResponse,
)
async def stream_chat_completion(
    session_id: int,
    payload: ChatMessageCreate,
    request: Request,
    chat_service: Annotated[ChatService, Depends(get_chat_service)],
    rag_service: Annotated[RagService, Depends(get_rag_service)],
    top_k: Annotated[int, Query(ge=1, le=20)] = settings.rag_top_k,
) -> StreamingResponse:
    # 1. Rate Limiting Check (by client host or session_id)
    client_ip = request.client.host if request.client else "unknown"
    rate_limit_key = f"{client_ip}:{session_id}"
    rate_limiter.check_and_record(rate_limit_key)

    # 2. Prompt Firewall Inspection (before HTTP stream starts)
    clean_content = PromptFirewall.inspect(payload.content)

    # 3. Verify session exists
    session_detail = await chat_service.get_session_detail(session_id)
    if not session_detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session {session_id} not found",
        )

    # 4. Stream with Similarity Filter & Token Clamps
    event_generator = rag_service.stream_rag_response(
        session_id=session_id,
        question=clean_content,
        top_k=top_k,
        max_tokens=payload.max_tokens,
        response_style=payload.response_style,
        reasoning_effort=payload.reasoning_effort,
        images=payload.images,
    )

    return StreamingResponse(
        event_generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
