import time
from typing import Any

from azure.core.credentials import AzureKeyCredential
from azure.search.documents.aio import SearchClient
from azure.search.documents.models import VectorizedQuery
from openai import AsyncOpenAI

from app.core.config import Settings


class AzureSearchService:
    """Generate query embeddings and retrieve chunks from Azure AI Search."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.search_client = SearchClient(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
            credential=AzureKeyCredential(settings.azure_search_admin_key),
        )
        # Your existing Foundry project uses the OpenAI-compatible /openai/v1 endpoint.
        self.openai_client = AsyncOpenAI(
            api_key=settings.azure_openai_api_key,
            base_url=settings.azure_openai_endpoint,
        )

    async def generate_embedding(self, text: str) -> list[float]:
        response = await self.openai_client.embeddings.create(
            model=self.settings.azure_openai_embedding_deployment,
            input=text,
        )
        return response.data[0].embedding

    async def search_documents(self, question: str) -> dict[str, Any]:
        started = time.perf_counter()

        embedding_started = time.perf_counter()
        query_vector = await self.generate_embedding(question)
        embedding_latency_ms = round(
            (time.perf_counter() - embedding_started) * 1000, 2
        )

        vector_query = VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=self.settings.top_k,
            fields=self.settings.azure_search_vector_field,
        )

        search_started = time.perf_counter()

        search_kwargs: dict[str, Any] = {
            "search_text": question,
            "vector_queries": [vector_query],
            "query_type": "semantic",
            "semantic_configuration_name": (
                self.settings.azure_search_semantic_config
            ),
            "top": self.settings.top_k,
            "select": [
                "id",
                "file_name",
                "page_number",
                "chunk_number",
                self.settings.azure_search_content_field,
            ],
        }

        # Preserve the original single-file filter when configured.
        # Escape apostrophes according to OData string literal rules.
        if self.settings.azure_search_file_filter:
            safe_file_name = self.settings.azure_search_file_filter.replace(
                "'", "''"
            )
            search_kwargs["filter"] = f"file_name eq '{safe_file_name}'"

        results = await self.search_client.search(**search_kwargs)

        chunks: list[dict[str, Any]] = []
        async for rank, result in enumerate_async(results):
            chunks.append(
                {
                    "rank": rank,
                    "id": result.get("id"),
                    "file_name": result.get("file_name"),
                    "page_number": result.get("page_number"),
                    "chunk_number": result.get("chunk_number"),
                    "content": result.get(
                        self.settings.azure_search_content_field
                    ),
                    "search_score": result.get("@search.score"),
                    "semantic_score": result.get("@search.reranker_score"),
                }
            )

        search_latency_ms = round(
            (time.perf_counter() - search_started) * 1000, 2
        )
        retrieval_latency_ms = round(
            (time.perf_counter() - started) * 1000, 2
        )

        search_scores = [
            item["search_score"]
            for item in chunks
            if item["search_score"] is not None
        ]
        semantic_scores = [
            item["semantic_score"]
            for item in chunks
            if item["semantic_score"] is not None
        ]

        metrics = {
            "embedding_latency_ms": embedding_latency_ms,
            "search_latency_ms": search_latency_ms,
            "retrieval_latency_ms": retrieval_latency_ms,
            "retrieved_count": len(chunks),
            "average_search_score": (
                round(sum(search_scores) / len(search_scores), 4)
                if search_scores else None
            ),
            "average_semantic_score": (
                round(sum(semantic_scores) / len(semantic_scores), 4)
                if semantic_scores else None
            ),
            "empty_results": not chunks,
        }

        return {"chunks": chunks, "metrics": metrics}

    async def close(self) -> None:
        await self.search_client.close()
        await self.openai_client.close()


async def enumerate_async(async_iterable):
    """Async equivalent of enumerate for Azure's async search result pager."""
    index = 0
    async for item in async_iterable:
        index += 1
        yield index, item
