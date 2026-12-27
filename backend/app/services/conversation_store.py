
import logging
from datetime import datetime, timezone

from azure.core.exceptions import ResourceNotFoundError
from azure.data.tables.aio import TableClient
from azure.identity.aio import DefaultAzureCredential

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ConversationStore:

    def __init__(self):
        settings = get_settings()

        self.credential = DefaultAzureCredential()

        self.table_client = TableClient(
            endpoint=settings.azure_storage_table_endpoint,
            table_name=settings.azure_storage_table_name,
            credential=self.credential,
        )

    async def create_conversation(
        self,
        user_id: str,
        conversation_id: str,
    ) -> None:
        entity = {
            "PartitionKey": user_id,
            "RowKey": conversation_id,
            "CreatedAt": datetime.now(timezone.utc),
            "LastActivityAt": datetime.now(timezone.utc),
            "MessageCount": 0,
            "IsActive": True,
        }

        await self.table_client.create_entity(entity=entity)

        logger.info(
            "Conversation ownership created for user_id=%s",
            user_id,
        )

    async def verify_ownership(
        self,
        user_id: str,
        conversation_id: str,
    ) -> bool:
        try:
            await self.table_client.get_entity(
                partition_key=user_id,
                row_key=conversation_id,
            )
            return True

        except ResourceNotFoundError:
            return False

    async def update_activity(
        self,
        user_id: str,
        conversation_id: str,
    ) -> None:
        entity = await self.table_client.get_entity(
            partition_key=user_id,
            row_key=conversation_id,
        )

        entity["LastActivityAt"] = datetime.now(timezone.utc)
        entity["MessageCount"] = entity.get("MessageCount", 0) + 1

        await self.table_client.update_entity(
            entity=entity,
            mode="Merge",
        )

    async def close(self):
        await self.table_client.close()
        await self.credential.close()
