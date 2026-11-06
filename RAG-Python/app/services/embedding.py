"""Clean, decoupled embedding service implementations using LangChain."""

import logging

from langchain_ollama import OllamaEmbeddings

from app.core.config import settings
from app.schemas.document import BaseEmbeddingService

logger = logging.getLogger(__name__)


class LangChainOllamaEmbeddingService(BaseEmbeddingService):
    """Embedding service backed by LangChain's OllamaEmbeddings."""

    def __init__(
        self,
        base_url: str = settings.ollama_base_url,
        model: str = settings.ollama_embedding_model,
    ) -> None:
        self._embeddings = OllamaEmbeddings(
            base_url=base_url,
            model=model,
        )

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await self._embeddings.aembed_documents(texts)

    async def embed_query(self, text: str) -> list[float]:
        return await self._embeddings.aembed_query(text)
