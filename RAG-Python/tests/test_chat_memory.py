"""Tests for Phase 3 conversational memory, chat models, and LangChain message history."""

from app.models.chat import ChatMessage, MessageRole
from app.models.document import Document, DocumentChunk
from app.repositories.chat import ChatRepository
from app.services.chat import ChatService, convert_db_messages_to_langchain
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession
from tests.test_documents_api import MockEmbeddingService


def test_convert_db_messages_to_langchain() -> None:
    db_messages = [
        ChatMessage(id=1, session_id=1, role=MessageRole.SYSTEM, content="System prompt"),
        ChatMessage(id=2, session_id=1, role=MessageRole.USER, content="Hello assistant"),
        ChatMessage(id=3, session_id=1, role=MessageRole.ASSISTANT, content="Hello human"),
    ]

    lc_msgs = convert_db_messages_to_langchain(db_messages)
    assert len(lc_msgs) == 3
    assert isinstance(lc_msgs[0], SystemMessage)
    assert lc_msgs[0].content == "System prompt"
    assert isinstance(lc_msgs[1], HumanMessage)
    assert lc_msgs[1].content == "Hello assistant"
    assert isinstance(lc_msgs[2], AIMessage)
    assert lc_msgs[2].content == "Hello human"


async def test_chat_repository_and_service_lifecycle(
    session_factory: type[AsyncSession],
) -> None:
    async with session_factory() as session:
        mock_embedding = MockEmbeddingService()
        service = ChatService(session=session, embedding_service=mock_embedding)

        # 1. Create chat session
        created_session = await service.create_session(title="Research Session")
        assert created_session.id > 0
        assert created_session.title == "Research Session"
        assert created_session.message_count == 0

        # 2. Add messages
        msg1 = await service.add_message(
            session_id=created_session.id,
            role=MessageRole.USER,
            content="What is FastAPI?",
        )
        assert msg1.id > 0
        assert msg1.role == MessageRole.USER
        assert msg1.content == "What is FastAPI?"

        msg2 = await service.add_message(
            session_id=created_session.id,
            role=MessageRole.ASSISTANT,
            content="FastAPI is a modern async web framework.",
        )
        assert msg2.id > 0
        assert msg2.role == MessageRole.ASSISTANT

        # 3. Retrieve session detail with messages
        detail = await service.get_session_detail(session_id=created_session.id)
        assert detail is not None
        assert detail.id == created_session.id
        assert detail.message_count == 2
        assert len(detail.messages) == 2
        assert detail.messages[0].content == "What is FastAPI?"
        assert detail.messages[1].content == "FastAPI is a modern async web framework."

        # 4. List sessions
        sessions = await service.list_sessions()
        assert len(sessions) >= 1
        found = next((s for s in sessions if s.id == created_session.id), None)
        assert found is not None
        assert found.message_count == 2

        # 5. LangChain history formatting
        history = await service.get_langchain_history(session_id=created_session.id)
        assert len(history) == 2
        assert isinstance(history[0], HumanMessage)
        assert history[0].content == "What is FastAPI?"
        assert isinstance(history[1], AIMessage)
        assert history[1].content == "FastAPI is a modern async web framework."


async def test_chat_repository_not_found(session_factory: type[AsyncSession]) -> None:
    async with session_factory() as session:
        repo = ChatRepository(session)
        res = await repo.get_session(999999)
        assert res is None


async def test_get_messages_returns_most_recent_window_in_order(
    session_factory: type[AsyncSession],
) -> None:
    async with session_factory() as session:
        service = ChatService(session=session, embedding_service=MockEmbeddingService())
        created = await service.create_session(title="Sliding window")
        for index in range(6):
            await service.add_message(
                session_id=created.id,
                role=MessageRole.USER,
                content=f"message-{index}",
            )

        history = await service.get_langchain_history(session_id=created.id, limit=3)

        assert [str(message.content) for message in history] == [
            "message-3",
            "message-4",
            "message-5",
        ]


async def test_search_similar_chunks_skips_navigation_chunks(
    session_factory: type[AsyncSession],
) -> None:
    async with session_factory() as session:
        document = Document(title="Policy", source="test:navigation-filter")
        session.add(document)
        await session.flush()

        session.add_all(
            [
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=0,
                    content="Introduction .... 1",
                    embedding=[0.1] * 768,
                    chunk_metadata={"chunk_index": 0, "is_navigation": True},
                ),
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=1,
                    content="The policy is reviewed annually.",
                    embedding=[0.1] * 768,
                    chunk_metadata={"chunk_index": 1, "is_navigation": False},
                ),
            ]
        )
        await session.commit()

        repo = ChatRepository(session)
        results = await repo.search_similar_chunks([0.1] * 768, top_k=1)

        assert [result.content for result in results] == ["The policy is reviewed annually."]
