"""Shared API dependencies."""

from typing import Annotated

from fastapi import Depends
from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db_session
from app.repositories.document import DocumentRepository
from app.schemas.document import BaseEmbeddingService
from app.services.chat import ChatService
from app.services.embedding import LangChainOllamaEmbeddingService
from app.services.ingestion import IngestionService
from app.services.rag import RagService


def get_embedding_service() -> BaseEmbeddingService:
    """Dependency provider for embedding service."""
    return LangChainOllamaEmbeddingService()


def get_chat_model() -> BaseChatModel:
    """Dependency provider for the LLM chat model."""
    return ChatOllama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_llm_model,
        temperature=0.2,
        reasoning=settings.ollama_reasoning_effort,
        keep_alive=settings.ollama_keep_alive,
    )


def get_ingestion_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    embedding_service: Annotated[BaseEmbeddingService, Depends(get_embedding_service)],
) -> IngestionService:
    return IngestionService(
        session=session,
        repository=DocumentRepository(session),
        embedding_service=embedding_service,
    )


def get_chat_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    embedding_service: Annotated[BaseEmbeddingService, Depends(get_embedding_service)],
) -> ChatService:
    return ChatService(
        session=session,
        embedding_service=embedding_service,
    )


def get_rag_service(
    chat_service: Annotated[ChatService, Depends(get_chat_service)],
    llm: Annotated[BaseChatModel, Depends(get_chat_model)],
) -> RagService:
    return RagService(
        chat_service=chat_service,
        llm=llm,
    )
