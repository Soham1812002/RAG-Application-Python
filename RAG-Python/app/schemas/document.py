"""Domain schemas and protocols for document ingestion and embeddings."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DocumentCreate(BaseModel):
    """Payload for ingesting a document."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, description="Raw text content to be chunked and indexed")
    source: str | None = Field(default=None, max_length=500)
    metadata: dict[str, Any] | None = None


class DocumentChunkRead(BaseModel):
    """Chunk representation."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    chunk_index: int
    content: str
    chunk_metadata: dict[str, Any] | None = None
    created_at: datetime


class DocumentRead(BaseModel):
    """Document summary schema."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    title: str
    source: str | None = None
    doc_metadata: dict[str, Any] | None = None
    chunk_count: int = 0
    created_at: datetime
    updated_at: datetime


class DocumentList(BaseModel):
    """Paginated list of documents."""

    items: list[DocumentRead]
    total: int
    limit: int
    offset: int


class BaseEmbeddingService(ABC):
    """Abstract contract for generating vector embeddings."""

    @abstractmethod
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of document chunks."""
        ...

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]:
        """Generate embedding for a single search query."""
        ...
