import asyncio

from app.core.config import get_settings
from app.services.llm import LLMService


async def main():
    service = LLMService(get_settings())

    try:
        questions = [
            "What is the annual leave policy?",
            "Remember that I am a .NET developer.",
            "What do you remember about me?",
            "Based on my experience, what does the company learning policy recommend?",
        ]

        for question in questions:
            intent = await service.classify_question(question)

            print(f"Question: {question}")
            print(f"Intent: {intent}")
            print("-" * 50)

    finally:
        await service.close()


if __name__ == "__main__":
    asyncio.run(main())
