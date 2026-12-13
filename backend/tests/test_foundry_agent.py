
import os
import time

from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient

load_dotenv()

endpoint = os.getenv("AZURE_FOUNDRY_AGENT_PROJECT_ENDPOINT")
agent_name = os.getenv("AZURE_FOUNDRY_AGENT_NAME")

# Same identity must be used in both conversations.
user_id = "local-dev-user-001"


def main():
    with DefaultAzureCredential() as credential:
        with AIProjectClient(
            endpoint=endpoint,
            credential=credential,
            allow_preview=True,
        ) as project:

            with project.get_openai_client(
                agent_name=agent_name
            ) as client:

                # CONVERSATION 1: Store information
                conversation1 = client.conversations.create()

                print("Conversation 1:", conversation1.id)

                response1 = client.responses.create(
                    conversation=conversation1.id,
                    input=(
                        "Please remember this about me: "
                        "I am a .NET developer with 8 years of experience. "
                        "I am learning Python and Azure AI to become an "
                        "AI Full Stack Developer."
                    ),
                    extra_headers={
                        "x-memory-user-id": user_id
                    },
                )

                print("\nFirst response:")
                print(response1.output_text)

                # Allow Memory Store to process the conversation.
                print("\nWaiting for memory processing...")
                time.sleep(65)

                # CONVERSATION 2: Test memory retrieval
                conversation2 = client.conversations.create()

                print("\nConversation 2:", conversation2.id)

                response2 = client.responses.create(
                    conversation=conversation2.id,
                    input="What do you know about my professional background and career goal?",
                    extra_headers={
                        "x-memory-user-id": user_id
                    },
                )

                print("\nMemory retrieval response:")
                print(response2.output_text)

                print("\nMemory test completed.")


if __name__ == "__main__":
    main()
