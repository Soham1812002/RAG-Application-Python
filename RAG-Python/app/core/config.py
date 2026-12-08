"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/fastapi"


class Settings(BaseSettings):
    """Validated runtime settings.

    Values come from environment variables or a local `.env` file. The default
    database URL is for local development only and is rejected in production.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "python-fastapi"
    environment: Literal["local", "test", "production"] = "local"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    database_url: str = DEFAULT_DATABASE_URL
    db_echo: bool = False
    cors_origins: list[str] = Field(default_factory=list)
    log_level: str = "INFO"

    # RAG / Vector Settings
    embedding_dimension: int = 768
    ollama_base_url: str = "http://localhost:11434"
    ollama_embedding_model: str = "nomic-embed-text"
    ollama_llm_model: str = "gemma4:e2b"
    ollama_reasoning_effort: Literal["low", "medium", "high"] = "medium"
    ollama_keep_alive: str = "30m"

    # Prompt & Embedding Cache Settings
    prompt_cache_enabled: bool = True
    prompt_cache_ttl_seconds: int = 3600
    prompt_cache_max_entries: int = 500
    prompt_cache_semantic_threshold: float = 0.96

    # Retrieval / reranking settings
    rag_top_k: int = 6
    rag_candidate_pool: int = 20
    rag_hybrid_search_enabled: bool = True
    rag_hybrid_keyword_weight: float = 0.3
    rag_reranker_enabled: bool = True
    rag_reranker_max_candidates: int = 6
    rag_reranker_max_chunk_chars: int = 400

    # Conversation history compaction (applied only to the injected history)
    history_max_messages: int = 20
    history_compaction_enabled: bool = True
    history_compaction_token_threshold: int = 1500
    history_compaction_keep_last: int = 4

    # LLM Firewall, Budget & Guardrail Settings
    llm_max_output_tokens: int = 512
    rag_min_similarity_threshold: float = 0.40
    session_max_tokens_budget: int = 25000
    rate_limit_requests_per_minute: int = 20
    prompt_min_length: int = 3
    prompt_max_length: int = 2000

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if not self.api_v1_prefix.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'")

        if self.environment == "production":
            if self.debug:
                raise ValueError("DEBUG must be false in production")
            if self.database_url == DEFAULT_DATABASE_URL:
                raise ValueError("DATABASE_URL must be configured in production")
            if not self.database_url.startswith("postgresql"):
                raise ValueError("Production DATABASE_URL must use PostgreSQL")
            if "*" in self.cors_origins:
                raise ValueError("Wildcard CORS origins are not allowed in production")

        return self


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached for tests)."""

    return Settings()


settings = get_settings()
