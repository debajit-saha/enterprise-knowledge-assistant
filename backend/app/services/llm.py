import time
from typing import Any

from openai import AsyncOpenAI

from app.core.config import Settings


class LLMService:
    """Call the configured Azure AI Foundry chat deployment."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = AsyncOpenAI(
            api_key=settings.azure_openai_api_key,
            base_url=settings.azure_openai_endpoint,
        )

    async def classify_question(
        self,
        question: str,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        history = history or []

        messages = [
            {
                "role": "system",
                "content": """
    You are an intent classifier for an enterprise knowledge assistant.

    Classify the user's latest question into exactly one category:

    DOCUMENT:
    Questions requiring information from enterprise documents,
    policies, handbooks, or company-specific knowledge.

    MEMORY:
    Questions about remembering, storing, or recalling
    personal information shared by the user across conversations.

    MIXED:
    Questions requiring both enterprise document information
    and relevant personal information about the user.

    GENERAL:
    General knowledge, programming, technical explanations,
    conceptual questions, and topics that do not require
    enterprise documents or personal memories.

    Classification rules:
    - Consider conversation history when determining intent.
    - Resolve follow-up questions using the previous messages.
    - Prefer DOCUMENT when the question asks about company policies
    or information contained in enterprise documents.
    - Prefer MEMORY when the question asks about the user's personal
    information or previously shared details.
    - Use MIXED only when both enterprise documents and personal
    information are genuinely required.
    - Use GENERAL for independent general knowledge questions.

    Return only one word:
    DOCUMENT, MEMORY, MIXED, or GENERAL.
                """.strip(),
            },
            *history[-10:],
            {
                "role": "user",
                "content": question,
            },
        ]

        response = await self.client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=messages,
            temperature=0,
        )

        intent = (
            response.choices[0].message.content or "DOCUMENT"
        ).strip().upper()

        if intent not in {"DOCUMENT", "MEMORY", "MIXED", "GENERAL"}:
            intent = "DOCUMENT"

        return intent

    async def rewrite_query(
        self,
        question: str,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        history = history or []

        if not history:
            return {
                "search_query": question,
                "metrics": {
                    "rewrite_latency_ms": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                },
            }

        messages = [
            {
                "role": "system",
                "content": """
    You rewrite user questions into standalone search queries.

    Use the conversation history to understand the context
    of the latest question.

    Rules:
    - Preserve the user's actual intent.
    - Resolve references such as "it", "that", and "what about".
    - Do not answer the question.
    - Do not add information that is not supported by the conversation.
    - Return only the rewritten search query.
    """.strip(),
            },
            *history[-10:],
            {
                "role": "user",
                "content": question,
            },
        ]

        started = time.perf_counter()

        response = await self.client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=messages,
            temperature=0,
        )

        latency_ms = round(
            (time.perf_counter() - started) * 1000, 2
        )

        search_query = (
            response.choices[0].message.content or question
        ).strip()

        usage = response.usage

        return {
            "search_query": search_query or question,
            "metrics": {
                "rewrite_latency_ms": latency_ms,
                "input_tokens": usage.prompt_tokens if usage else 0,
                "output_tokens": usage.completion_tokens if usage else 0,
            },
        }

    async def close(self) -> None:
        await self.client.close()
