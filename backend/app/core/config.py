from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_env: str = "development"
    log_level: str = "INFO"

    # CORS
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173"
    )

    # Azure OpenAI / Foundry
    azure_openai_endpoint: str
    azure_openai_deployment: str
    azure_openai_api_key: str
    azure_openai_embedding_deployment: str

    # Azure AI Search
    azure_search_endpoint: str
    azure_search_index: str
    azure_search_vector_field: str = "contentVector"
    azure_search_content_field: str = "content"
    azure_search_semantic_config: str = "handbook-semantic-config"
    azure_search_file_filter: str | None = None

    # Azure AI Foundry Agent
    azure_foundry_agent_project_endpoint: str | None = None
    azure_foundry_agent_name: str | None = None

    # Microsoft Entra ID authentication
    entra_tenant_id: str
    entra_api_audience: str
    entra_web_client_id: str

    azure_storage_table_endpoint: str
    azure_storage_table_name: str = "ConversationOwnership"

    # Retrieval
    top_k: int = 3

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Create settings once and reuse them throughout the application."""
    return Settings()
