import asyncio

from azure.data.tables.aio import TableClient
from azure.identity.aio import DefaultAzureCredential

from app.core.config import get_settings


async def main():
    settings = get_settings()

    credential = DefaultAzureCredential()

    table_client = TableClient(
        endpoint=settings.azure_storage_table_endpoint,
        table_name=settings.azure_storage_table_name,
        credential=credential,
    )

    try:
        # Test connection by inserting an entity
        entity = {
            "PartitionKey": "test-user-001",
            "RowKey": "test-conversation-001",
            "MessageCount": 5,
            "IsActive": True,
        }

        await table_client.create_entity(entity=entity)

        print("Entity created successfully!")

        # Read the entity
        result = await table_client.get_entity(
            partition_key="test-user-001",
            row_key="test-conversation-001",
        )

        print("Entity retrieved successfully!")
        print("MessageCount:", result["MessageCount"])

        # Clean up test entity
        await table_client.delete_entity(
            partition_key="test-user-001",
            row_key="test-conversation-001",
        )

        print("Test entity deleted successfully!")

    finally:
        await table_client.close()
        await credential.close()


if __name__ == "__main__":
    asyncio.run(main())
