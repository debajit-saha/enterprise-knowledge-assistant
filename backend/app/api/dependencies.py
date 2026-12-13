
from collections.abc import AsyncIterator

from app.core.config import get_settings
from app.services.azure_search import AzureSearchService
from app.services.llm import LLMService
from app.services.foundry_conversation import FoundryConversationService
from app.services.rag import RAGService


async def get_rag_service() -> AsyncIterator[RAGService]:
    """Create request-scoped Azure clients and close them after the request."""

    settings = get_settings()

    search_service = AzureSearchService(settings)
    llm_service = LLMService(settings)
    foundry_service = FoundryConversationService()

    try:
        yield RAGService(
            search_service=search_service,
            llm_service=llm_service,
            foundry_service=foundry_service,
        )
    finally:
        await search_service.close()
        await llm_service.close()
        foundry_service.close()
