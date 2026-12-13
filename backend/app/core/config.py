from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"

    azure_openai_endpoint: str
    azure_openai_deployment: str
    azure_openai_api_key: str
    azure_openai_embedding_deployment: str

    azure_search_endpoint: str
    azure_search_admin_key: str
    azure_search_index: str
    azure_search_vector_field: str = "contentVector"
    azure_search_content_field: str = "content"
    azure_search_semantic_config: str = "handbook-semantic-config"
    azure_search_file_filter: str | None = None

    top_k: int = 3


@lru_cache
def get_settings() -> Settings:
    """Create settings once and reuse them throughout the application."""
    return Settings()
