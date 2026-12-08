"""Chat service coordinating conversational history, vector search, and LangChain integration."""

import logging
from collections.abc import Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ChatMessage, MessageRole
from app.repositories.chat import ChatRepository
from app.schemas.chat import (
    ChatMessageRead,
    ChatSessionDetail,
    ChatSessionRead,
    RetrievedChunk,
)
from app.schemas.document import BaseEmbeddingService
from app.services.embedding import LangChainOllamaEmbeddingService

logger = logging.getLogger(__name__)


def convert_db_messages_to_langchain(
    messages: Sequence[ChatMessage],
    max_history_images: int = 2,
) -> list[BaseMessage]:
    """Convert persistent database ChatMessage records into LangChain BaseMessage objects.

    Re-attaches up to ``max_history_images`` most recent user images so follow-up
    turns in a session can reference earlier images without unbounded token growth.
    """
    # Identify which messages (scanning newest-first) can retain their images
    remaining_images = max_history_images
    retain_images_for_idx: dict[int, list[str]] = {}
    for idx in range(len(messages) - 1, -1, -1):
        msg = messages[idx]
        if msg.role == MessageRole.USER and msg.images and remaining_images > 0:
            slice_imgs = list(msg.images[-remaining_images:])
            retain_images_for_idx[idx] = slice_imgs
            remaining_images -= len(slice_imgs)

    lc_messages: list[BaseMessage] = []
    for idx, msg in enumerate(messages):
        if msg.role == MessageRole.USER:
            imgs = retain_images_for_idx.get(idx)
            if imgs:
                content_blocks: list[str | dict[str, object]] = [
                    {"type": "text", "text": msg.content},
                    *[{"type": "image_url", "image_url": {"url": img}} for img in imgs],
                ]
                lc_messages.append(HumanMessage(content=content_blocks))
            else:
                lc_messages.append(HumanMessage(content=msg.content))
        elif msg.role == MessageRole.ASSISTANT:
            lc_messages.append(AIMessage(content=msg.content))
        elif msg.role == MessageRole.SYSTEM:
            lc_messages.append(SystemMessage(content=msg.content))
    return lc_messages


class ChatService:
    """Service handling chat session lifecycle, history, and vector similarity retrieval."""

    def __init__(
        self,
        session: AsyncSession,
        embedding_service: BaseEmbeddingService | None = None,
    ) -> None:
        self._session = session
        self._repo = ChatRepository(session)
        self._embedding_service = embedding_service or LangChainOllamaEmbeddingService()

    async def create_session(self, title: str = "New Chat") -> ChatSessionRead:
        """Create a new chat session."""
        chat_session = await self._repo.create_session(title=title)
        await self._session.commit()
        await self._session.refresh(chat_session)
        return ChatSessionRead(
            id=chat_session.id,
            title=chat_session.title,
            message_count=0,
            created_at=chat_session.created_at,
            updated_at=chat_session.updated_at,
        )

    async def get_session_detail(self, session_id: int) -> ChatSessionDetail | None:
        """Get chat session with its full message history."""
        chat_session = await self._repo.get_session(session_id)
        if not chat_session:
            return None

        messages = [
            ChatMessageRead.model_validate(msg)
            for msg in sorted(chat_session.messages, key=lambda m: m.created_at)
        ]
        return ChatSessionDetail(
            id=chat_session.id,
            title=chat_session.title,
            message_count=len(messages),
            created_at=chat_session.created_at,
            updated_at=chat_session.updated_at,
            messages=messages,
        )

    async def list_sessions(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> list[ChatSessionRead]:
        """List chat sessions with message counts."""
        session_rows = await self._repo.list_sessions(limit=limit, offset=offset)
        return [
            ChatSessionRead(
                id=s.id,
                title=s.title,
                message_count=count,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
            for s, count in session_rows
        ]

    async def add_message(
        self,
        session_id: int,
        role: MessageRole,
        content: str,
        images: list[str] | None = None,
    ) -> ChatMessageRead:
        """Add a message to a chat session and commit."""
        message = await self._repo.add_message(
            session_id=session_id,
            role=role,
            content=content,
            images=images,
        )
        await self._session.commit()
        await self._session.refresh(message)
        return ChatMessageRead.model_validate(message)

    async def get_langchain_history(
        self,
        session_id: int,
        limit: int = 20,
    ) -> list[BaseMessage]:
        """Retrieve recent conversation history formatted for LangChain models."""
        db_messages = await self._repo.get_messages(session_id=session_id, limit=limit)
        return convert_db_messages_to_langchain(db_messages)

    async def check_token_budget(self, session_id: int, max_budget: int = 25000) -> int:
        """Check current estimated tokens consumed by this session; raise if exhausted."""
        total_tokens = await self._repo.get_session_total_tokens(session_id)
        return total_tokens

    async def retrieve_context_chunks(
        self,
        query: str,
        top_k: int = 4,
        candidate_pool: int | None = None,
    ) -> list[RetrievedChunk]:
        """Embed user query and retrieve top-k most similar document chunks using pgvector."""
        query_embedding = await self._embedding_service.embed_query(query)
        return await self._repo.search_similar_chunks(
            query_embedding=query_embedding,
            query_text=query,
            top_k=top_k,
            candidate_pool=candidate_pool,
        )
