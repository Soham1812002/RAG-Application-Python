"""Persistence operations for documents and document chunks."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.document import Document, DocumentChunk


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_document(self, document: Document) -> Document:
        self._session.add(document)
        await self._session.flush()
        return document

    async def add_chunks(self, chunks: list[DocumentChunk]) -> list[DocumentChunk]:
        self._session.add_all(chunks)
        await self._session.flush()
        return chunks

    async def get_document(self, document_id: int) -> Document | None:
        statement = (
            select(Document)
            .where(Document.id == document_id)
            .options(selectinload(Document.chunks))
        )
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def list_documents(
        self, *, limit: int = 20, offset: int = 0
    ) -> list[tuple[Document, int]]:
        """List documents along with their chunk counts."""
        statement = (
            select(Document, func.count(DocumentChunk.id).label("chunk_count"))
            .outerjoin(DocumentChunk, Document.id == DocumentChunk.document_id)
            .group_by(Document.id)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(statement)
        return [(row[0], int(row[1])) for row in result.all()]

    async def count_documents(self) -> int:
        statement = select(func.count(Document.id))
        result = await self._session.execute(statement)
        return int(result.scalar_one())

    async def delete_document(self, document: Document) -> None:
        await self._session.delete(document)
        await self._session.flush()
