"""Document ingestion pipeline orchestrating chunking, embeddings, and persistence."""

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError
from app.models.document import Document, DocumentChunk
from app.repositories.document import DocumentRepository
from app.schemas.document import (
    BaseEmbeddingService,
    DocumentCreate,
    DocumentList,
    DocumentRead,
)
from app.services.cache import prompt_cache
from app.services.chunking import CHUNKER_VERSION, Chunker

logger = logging.getLogger(__name__)


class IngestionService:
    """Orchestrates document chunking (via LangChain), vector embeddings, and storage."""

    def __init__(
        self,
        session: AsyncSession,
        repository: DocumentRepository,
        embedding_service: BaseEmbeddingService,
        chunk_size: int = 1000,
        chunk_overlap: int = 150,
    ) -> None:
        self._session = session
        self._repository = repository
        self._embedding_service = embedding_service
        self._chunker = Chunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    async def ingest_document(self, payload: DocumentCreate) -> DocumentRead:
        """Splits document text into chunks, generates embeddings, and saves to database."""
        # 1. Structure-aware chunking (headings, pages, sentence boundaries)
        text_chunks = self._chunker.chunk(payload.content, document_title=payload.title)
        if not text_chunks:
            raise AppError("Document content is empty after text normalization.")

        logger.info("Splitting document '%s' into %d chunks", payload.title, len(text_chunks))

        # 2. Compute embeddings.  The stored content already carries its heading
        # prefix, so no separate embedding transform is required.
        embeddings = await self._embedding_service.embed_documents(
            [chunk.content for chunk in text_chunks]
        )

        # 3. Create document record and record the chunking configuration used
        doc_metadata = dict(payload.metadata or {})
        doc_metadata["_chunking"] = {
            "chunker_version": CHUNKER_VERSION,
            "chunk_size": self._chunker.chunk_size,
            "chunk_overlap": self._chunker.chunk_overlap,
        }
        document = Document(
            title=payload.title,
            source=payload.source,
            doc_metadata=doc_metadata,
        )
        await self._repository.add_document(document)

        # 4. Create document chunk records
        chunks: list[DocumentChunk] = []
        total_chunks = len(text_chunks)
        for index, (chunk_data, embedding) in enumerate(zip(text_chunks, embeddings, strict=True)):
            chunk = DocumentChunk(
                document_id=document.id,
                chunk_index=index,
                content=chunk_data.content,
                embedding=embedding,
                chunk_metadata={
                    "chunk_index": index,
                    "total_chunks": total_chunks,
                    "heading_path": list(chunk_data.heading_path),
                    "page": chunk_data.page,
                    "start_offset": chunk_data.start_offset,
                    "char_count": chunk_data.char_count,
                    "chunker_version": CHUNKER_VERSION,
                    "is_navigation": chunk_data.is_navigation,
                },
            )
            chunks.append(chunk)

        await self._repository.add_chunks(chunks)
        await self._commit()
        await self._session.refresh(document)
        prompt_cache.invalidate()

        return DocumentRead(
            id=document.id,
            title=document.title,
            source=document.source,
            doc_metadata=document.doc_metadata,
            chunk_count=len(chunks),
            created_at=document.created_at,
            updated_at=document.updated_at,
        )

    async def list_documents(self, *, limit: int = 20, offset: int = 0) -> DocumentList:
        rows = await self._repository.list_documents(limit=limit, offset=offset)
        total = await self._repository.count_documents()

        items = [
            DocumentRead(
                id=doc.id,
                title=doc.title,
                source=doc.source,
                doc_metadata=doc.doc_metadata,
                chunk_count=count,
                created_at=doc.created_at,
                updated_at=doc.updated_at,
            )
            for doc, count in rows
        ]
        return DocumentList(items=items, total=total, limit=limit, offset=offset)

    async def get_document(self, document_id: int) -> DocumentRead:
        doc = await self._repository.get_document(document_id)
        if doc is None:
            raise NotFoundError(f"Document {document_id} not found.")

        return DocumentRead(
            id=doc.id,
            title=doc.title,
            source=doc.source,
            doc_metadata=doc.doc_metadata,
            chunk_count=len(doc.chunks),
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )

    async def delete_document(self, document_id: int) -> None:
        doc = await self._repository.get_document(document_id)
        if doc is None:
            raise NotFoundError(f"Document {document_id} not found.")
        await self._repository.delete_document(doc)
        await self._commit()
        prompt_cache.invalidate()

    async def _commit(self) -> None:
        try:
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            raise
