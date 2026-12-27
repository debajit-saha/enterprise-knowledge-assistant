
import asyncio
import logging
import time
from typing import Any

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class FoundryConversationService:

    def __init__(self) -> None:
        settings = get_settings()

        agent_endpoint = settings.azure_foundry_agent_project_endpoint
        agent_name = settings.azure_foundry_agent_name

        if not agent_endpoint or not agent_name:
            raise ValueError(
                "Foundry Agent configuration is missing"
            )

        # Local: Azure CLI / developer credentials.
        # Azure: App Service Managed Identity.
        self.credential = DefaultAzureCredential()

        self.project = AIProjectClient(
            endpoint=agent_endpoint,
            credential=self.credential,
            allow_preview=True,
        )

        self.openai = self.project.get_openai_client(
            agent_name=agent_name
        )

        logger.info("Foundry Conversation Service initialized")

    async def create_conversation(self) -> str:
        conversation = await asyncio.to_thread(
            self.openai.conversations.create
        )

        return conversation.id

    async def get_history(
        self,
        conversation_id: str,
        limit: int = 10,
    ) -> list[dict[str, str]]:

        items = await asyncio.to_thread(
            self.openai.conversations.items.list,
            conversation_id=conversation_id,
            limit=100,
            order="desc",
        )

        messages = []

        for item in items.data:
            if getattr(item, "type", None) != "message":
                continue

            role = getattr(item, "role", None)

            if role not in ("user", "assistant"):
                continue

            content_parts = getattr(item, "content", [])
            content = []

            for part in content_parts:
                text = getattr(part, "text", None)

                if text:
                    content.append(text)

            message_text = "\n".join(content).strip()

            marker = "Latest user question:"

            if role == "user":
                if marker not in message_text:
                    continue

                message_text = message_text.split(
                    marker, 1
                )[1].strip()

            if message_text:
                messages.append({
                    "role": role,
                    "content": message_text,
                })

        messages.reverse()

        return messages[-limit:]

    async def send_message(
        self,
        conversation_id: str,
        message: str,
        user_id: str,
    ) -> dict[str, Any]:

        started = time.perf_counter()

        response = await asyncio.to_thread(
            self.openai.responses.create,
            conversation=conversation_id,
            input=message,
            extra_headers={
                "x-memory-user-id": user_id
            },
        )

        latency_ms = round(
            (time.perf_counter() - started) * 1000,
            2,
        )

        usage = getattr(response, "usage", None)

        input_tokens = (
            getattr(usage, "input_tokens", 0)
            if usage else 0
        )

        output_tokens = (
            getattr(usage, "output_tokens", 0)
            if usage else 0
        )

        return {
            "answer": response.output_text or "",
            "metrics": {
                "response_latency_ms": latency_ms,
                "answer_length": len(response.output_text or ""),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": (
                    getattr(usage, "total_tokens", 0)
                    if usage else 0
                ),
            },
        }

    def close(self) -> None:
        self.openai.close()
        self.project.close()
        self.credential.close()
