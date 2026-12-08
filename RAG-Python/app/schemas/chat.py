"""Pydantic schemas for chat sessions, messages, and vector retrieval."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.chat import MessageRole


class ChatSessionCreate(BaseModel):
    """Payload to create a new chat session."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(default="New Chat", max_length=255)


class ChatMessageCreate(BaseModel):
    """Payload for user sending a message with constraint parameters."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    content: str = Field(min_length=3, max_length=2000)
    max_tokens: int | None = Field(default=None, ge=32, le=1024)
    response_style: Literal["concise", "normal", "detailed"] = Field(default="normal")
    reasoning_effort: Literal["low", "medium", "high"] = Field(default="medium")
    images: list[str] = Field(default_factory=list, max_length=4)


class ChatMessageRead(BaseModel):
    """Response schema for a chat message."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    session_id: int
    role: MessageRole
    content: str
    images: list[str] | None = None
    created_at: datetime


class ChatSessionRead(BaseModel):
    """Summary schema for a chat session."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    title: str
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ChatSessionDetail(ChatSessionRead):
    """Detailed chat session including message history."""

    messages: list[ChatMessageRead] = Field(default_factory=list)


class RetrievedChunk(BaseModel):
    """Vector similarity retrieval result chunk."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    chunk_id: int
    document_id: int
    document_title: str
    content: str
    similarity_score: float
    rerank_score: float | None = None
    metadata: dict[str, Any] | None = None
