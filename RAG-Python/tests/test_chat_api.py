"""End-to-end tests for the Chat & Streaming RAG API endpoints."""

from collections.abc import AsyncIterator, Generator
from typing import Any

import pytest
from app.api.deps import get_chat_model, get_embedding_service
from app.main import app
from httpx import AsyncClient
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from tests.test_documents_api import MockEmbeddingService

CHAT_URL = "/api/v1/chat"


class MockChatModel(BaseChatModel):
    """Deterministic mock chat model that streams simulated tokens."""

    @property
    def _llm_type(self) -> str:
        return "mock-chat-model"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        text = "This is a mock assistant answer based on context."
        message = AIMessage(content=text)
        generation = ChatGeneration(message=message)
        return ChatResult(generations=[generation])

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        tokens = ["This ", "is ", "a ", "mock ", "streaming ", "answer."]
        for t in tokens:
            yield ChatGenerationChunk(message=AIMessageChunk(content=t), text=t)


@pytest.fixture(autouse=True)
def override_chat_dependencies() -> Generator[None]:
    app.dependency_overrides[get_embedding_service] = lambda: MockEmbeddingService()
    app.dependency_overrides[get_chat_model] = lambda: MockChatModel()
    yield
    app.dependency_overrides.pop(get_embedding_service, None)
    app.dependency_overrides.pop(get_chat_model, None)


async def test_chat_session_crud(client: AsyncClient) -> None:
    # 1. Create a session
    create_res = await client.post(f"{CHAT_URL}/sessions", json={"title": "RAG Q&A"})
    assert create_res.status_code == 201, create_res.text
    session_data = create_res.json()
    assert session_data["id"] > 0
    assert session_data["title"] == "RAG Q&A"
    assert session_data["message_count"] == 0
    session_id = session_data["id"]

    # 2. List sessions
    list_res = await client.get(f"{CHAT_URL}/sessions")
    assert list_res.status_code == 200
    sessions = list_res.json()
    assert any(s["id"] == session_id for s in sessions)

    # 3. Get session detail (initially empty)
    detail_res = await client.get(f"{CHAT_URL}/sessions/{session_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["title"] == "RAG Q&A"
    assert detail["messages"] == []


async def test_chat_stream_rag_flow(client: AsyncClient) -> None:
    # 0. Ingest a document first so vector similarity search finds context
    doc_payload = {
        "title": "FastAPI Guide",
        "content": "FastAPI routers allow modular route definitions with APIRouter.",
    }
    doc_res = await client.post("/api/v1/documents", json=doc_payload)
    assert doc_res.status_code == 201

    # 1. Create session
    create_res = await client.post(f"{CHAT_URL}/sessions", json={"title": "Doc Query"})
    assert create_res.status_code == 201
    session_id = create_res.json()["id"]

    # 2. Stream user question
    question_payload = {"content": "Can you explain how FastAPI routers work?"}
    response = await client.post(
        f"{CHAT_URL}/sessions/{session_id}/stream",
        json=question_payload,
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]

    sse_text = response.text
    assert "event: context" in sse_text
    assert "event: token" in sse_text
    assert "event: done" in sse_text
    assert "mock" in sse_text

    # 3. Verify conversation history is persisted in database
    detail_res = await client.get(f"{CHAT_URL}/sessions/{session_id}")
    assert detail_res.status_code == 200
    history = detail_res.json()
    assert history["message_count"] == 2
    assert len(history["messages"]) == 2

    user_msg = history["messages"][0]
    assert user_msg["role"] == "user"
    assert user_msg["content"] == "Can you explain how FastAPI routers work?"

    assistant_msg = history["messages"][1]
    assert assistant_msg["role"] == "assistant"
    assert assistant_msg["content"] == "This is a mock streaming answer."


async def test_stream_nonexistent_session_returns_404(client: AsyncClient) -> None:
    response = await client.post(
        f"{CHAT_URL}/sessions/999999/stream",
        json={"content": "Hello?"},
    )
    assert response.status_code == 404


async def test_stream_with_images_multimodal(client: AsyncClient) -> None:
    create_res = await client.post(f"{CHAT_URL}/sessions", json={"title": "Vision Test"})
    assert create_res.status_code == 201
    session_id = create_res.json()["id"]

    tiny_png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    response = await client.post(
        f"{CHAT_URL}/sessions/{session_id}/stream",
        json={
            "content": "What is in this image?",
            "images": [tiny_png],
        },
    )
    assert response.status_code == 200
    assert "event: done" in response.text
    assert "This is a mock streaming answer." in response.text

    # Turn 2: unrelated question
    r2 = await client.post(
        f"{CHAT_URL}/sessions/{session_id}/stream",
        json={"content": "Hello there!"},
    )
    assert r2.status_code == 200

    # Turn 3: follow-up referencing the earlier image
    r3 = await client.post(
        f"{CHAT_URL}/sessions/{session_id}/stream",
        json={"content": "What color was the earlier image?"},
    )
    assert r3.status_code == 200
    assert "event: done" in r3.text

    # Verify the image was persisted on the first user message
    detail_res = await client.get(f"{CHAT_URL}/sessions/{session_id}")
    assert detail_res.status_code == 200
    messages = detail_res.json()["messages"]
    assert messages[0]["images"] == [tiny_png]
