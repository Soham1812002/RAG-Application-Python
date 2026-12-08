"""Database persistence repository for vector similarity search and chat history."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.chat import ChatMessage, ChatSession, MessageRole
from app.models.document import Document, DocumentChunk
from app.schemas.chat import RetrievedChunk


class ChatRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- Chat Sessions & Messages ---

    async def create_session(self, title: str = "New Chat") -> ChatSession:
        chat_session = ChatSession(title=title)
        self._session.add(chat_session)
        await self._session.flush()
        return chat_session

    async def get_session(self, session_id: int) -> ChatSession | None:
        statement = (
            select(ChatSession)
            .where(ChatSession.id == session_id)
            .options(selectinload(ChatSession.messages))
        )
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def list_sessions(
        self, *, limit: int = 20, offset: int = 0
    ) -> list[tuple[ChatSession, int]]:
        statement = (
            select(ChatSession, func.count(ChatMessage.id).label("message_count"))
            .outerjoin(ChatMessage, ChatSession.id == ChatMessage.session_id)
            .group_by(ChatSession.id)
            .order_by(ChatSession.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(statement)
        return [(row[0], int(row[1])) for row in result.all()]

    async def add_message(
        self,
        session_id: int,
        role: MessageRole,
        content: str,
        images: list[str] | None = None,
    ) -> ChatMessage:
        message = ChatMessage(
            session_id=session_id,
            role=role,
            content=content,
            images=images or None,
        )
        self._session.add(message)
        await self._session.flush()
        return message

    async def get_messages(self, session_id: int, limit: int = 50) -> list[ChatMessage]:
        """Return the most recent ``limit`` messages in chronological order."""
        statement = (
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(limit)
        )
        result = await self._session.execute(statement)
        return list(reversed(result.scalars().all()))

    async def get_session_total_tokens(self, session_id: int) -> int:
        """Estimate tokens consumed in this session based on char length (~4 chars/token)."""
        statement = select(func.sum(func.length(ChatMessage.content))).where(
            ChatMessage.session_id == session_id
        )
        result = await self._session.execute(statement)
        total_chars = result.scalar() or 0
        return total_chars // 4

    # --- Vector Similarity Search ---

    async def search_similar_chunks(
        self,
        query_embedding: list[float],
        top_k: int = 4,
        candidate_pool: int | None = None,
        query_text: str | None = None,
    ) -> list[RetrievedChunk]:
        """Perform cosine distance similarity search using pgvector.

        Retrieves an over-sized candidate pool so navigation/TOC chunks can be
        dropped and a reranker has enough material to work with. Falls back
        gracefully on non-PostgreSQL dialects (such as SQLite in tests).
        """
        bind = self._session.bind
        dialect_name = bind.dialect.name if bind is not None else ""
        pool_size = max(candidate_pool or max(top_k * 3, top_k + 10), top_k)

        if dialect_name == "sqlite":
            statement = (
                select(
                    DocumentChunk.id.label("chunk_id"),
                    DocumentChunk.document_id,
                    Document.title.label("document_title"),
                    DocumentChunk.content,
                    DocumentChunk.chunk_metadata,
                )
                .join(Document, DocumentChunk.document_id == Document.id)
                .limit(pool_size)
            )
            result = await self._session.execute(statement)
            rows = [row for row in result.all() if not _is_navigation(row.chunk_metadata)][:top_k]
            return [
                RetrievedChunk(
                    chunk_id=row.chunk_id,
                    document_id=row.document_id,
                    document_title=row.document_title,
                    content=row.content,
                    similarity_score=1.0,
                    metadata=row.chunk_metadata,
                )
                for row in rows
            ]

        # PostgreSQL with pgvector cosine_distance operator (<=>) + optional FTS hybrid scoring
        from app.core.config import settings

        distance = DocumentChunk.embedding.cosine_distance(query_embedding).label("distance")
        use_hybrid = settings.rag_hybrid_search_enabled and bool(query_text and query_text.strip())

        if use_hybrid:
            ts_vector = func.to_tsvector("english", DocumentChunk.content)
            ts_query = func.plainto_tsquery("english", query_text)
            fts_rank = func.ts_rank_cd(ts_vector, ts_query).label("fts_rank")
            statement = (
                select(
                    DocumentChunk.id.label("chunk_id"),
                    DocumentChunk.document_id,
                    Document.title.label("document_title"),
                    DocumentChunk.content,
                    distance,
                    fts_rank,
                    DocumentChunk.chunk_metadata,
                )
                .join(Document, DocumentChunk.document_id == Document.id)
                .order_by(distance.asc())
                .limit(pool_size)
            )
        else:
            statement = (
                select(
                    DocumentChunk.id.label("chunk_id"),
                    DocumentChunk.document_id,
                    Document.title.label("document_title"),
                    DocumentChunk.content,
                    distance,
                    DocumentChunk.chunk_metadata,
                )
                .join(Document, DocumentChunk.document_id == Document.id)
                .order_by(distance.asc())
                .limit(pool_size)
            )

        result = await self._session.execute(statement)
        rows = [row for row in result.all() if not _is_navigation(row.chunk_metadata)]

        kw_weight = settings.rag_hybrid_keyword_weight if use_hybrid else 0.0
        retrieved: list[RetrievedChunk] = []
        for row in rows:
            dist_val = float(row.distance) if row.distance is not None else 1.0
            # Convert cosine distance to cosine similarity (1.0 - distance)
            vec_score = max(0.0, 1.0 - dist_val)
            if use_hybrid:
                fts_val = min(1.0, float(row.fts_rank or 0.0))
                sim_score = min(1.0, vec_score + kw_weight * fts_val)
            else:
                sim_score = vec_score
            retrieved.append(
                RetrievedChunk(
                    chunk_id=row.chunk_id,
                    document_id=row.document_id,
                    document_title=row.document_title,
                    content=row.content,
                    similarity_score=round(sim_score, 4),
                    metadata=row.chunk_metadata,
                )
            )

        if use_hybrid:
            retrieved.sort(key=lambda c: c.similarity_score, reverse=True)

        return retrieved[:top_k]


def _is_navigation(metadata: dict[str, object] | None) -> bool:
    """Return True when a chunk is flagged as table-of-contents / navigation."""
    return bool(metadata and metadata.get("is_navigation"))
