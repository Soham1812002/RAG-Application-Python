"""API tests for the document ingestion pipeline."""

from collections.abc import Generator
from typing import Any

import pytest
from app.api.deps import get_embedding_service
from app.main import app
from app.schemas.document import BaseEmbeddingService
from httpx import AsyncClient

DOCUMENTS_URL = "/api/v1/documents"


class MockEmbeddingService(BaseEmbeddingService):
    """Deterministic mock embedding service returning 768-dim vectors for SQLite tests."""

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        # Return a deterministic 768-float vector per chunk
        return [[0.01 * (i + 1)] * 768 for i in range(len(texts))]

    async def embed_query(self, text: str) -> list[float]:
        return [0.01] * 768


@pytest.fixture(autouse=True)
def override_embedding_service() -> Generator[None]:
    app.dependency_overrides[get_embedding_service] = lambda: MockEmbeddingService()
    yield
    app.dependency_overrides.pop(get_embedding_service, None)


async def test_ingest_document_creates_chunks_and_metadata(client: AsyncClient) -> None:
    payload: dict[str, Any] = {
        "title": "FastAPI Guide",
        "content": "FastAPI is a modern, fast web framework for building APIs with Python.\n\n"
        "It is based on standard Python type hints and Pydantic v2.\n\n"
        "It supports async concurrency and automatic Swagger documentation.",
        "source": "https://fastapi.tiangolo.com",
        "metadata": {"author": "Tiangolo", "category": "python"},
    }

    response = await client.post(DOCUMENTS_URL, json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["id"] > 0
    assert body["title"] == "FastAPI Guide"
    assert body["source"] == "https://fastapi.tiangolo.com"
    assert body["doc_metadata"]["author"] == "Tiangolo"
    assert body["doc_metadata"]["_chunking"]["chunker_version"] == 2
    assert body["chunk_count"] >= 1
    assert response.headers["location"].endswith(f"/api/v1/documents/{body['id']}")

    # Fetch document
    get_res = await client.get(f"{DOCUMENTS_URL}/{body['id']}")
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "FastAPI Guide"


async def test_list_and_delete_document(client: AsyncClient) -> None:
    # Ingest document
    create_res = await client.post(
        DOCUMENTS_URL,
        json={"title": "Temporary Doc", "content": "This document will be deleted."},
    )
    doc_id = create_res.json()["id"]

    # List documents
    list_res = await client.get(DOCUMENTS_URL)
    assert list_res.status_code == 200
    assert list_res.json()["total"] >= 1
    assert any(doc["id"] == doc_id for doc in list_res.json()["items"])

    # Delete document
    del_res = await client.delete(f"{DOCUMENTS_URL}/{doc_id}")
    assert del_res.status_code == 204

    # Verify 404
    assert (await client.get(f"{DOCUMENTS_URL}/{doc_id}")).status_code == 404


async def test_upload_text_file(client: AsyncClient) -> None:
    file_content = (
        b"# Architecture\n\nThis is a sample markdown architecture file.\n\nIt contains notes."
    )
    files = {"file": ("architecture.md", file_content, "text/markdown")}

    res = await client.post(
        f"{DOCUMENTS_URL}/upload", files=files, data={"title": "Custom Arch Title"}
    )
    assert res.status_code == 201
    body = res.json()
    assert body["title"] == "Custom Arch Title"
    assert body["chunk_count"] >= 1
    assert "upload:architecture.md" in body["source"]


async def test_upload_unsupported_file_type(client: AsyncClient) -> None:
    files = {"file": ("script.exe", b"binary-data", "application/octet-stream")}
    res = await client.post(f"{DOCUMENTS_URL}/upload", files=files)
    assert res.status_code == 400
    assert res.json()["code"] == "unsupported_file_type"
