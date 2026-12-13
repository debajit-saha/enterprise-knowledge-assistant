
from typing import Literal

from pydantic import BaseModel, Field


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000)
    # Foundry conversation ID. None means start a new conversation.
    conversation_id: str | None = None


class Source(BaseModel):
    file_name: str | None = None
    page_number: int | None = None
    chunk_number: int | None = None


class ChatResponse(BaseModel):
    question: str
    intent: Literal["DOCUMENT", "MEMORY", "MIXED", "GENERAL"]
    rewritten_query: str | None = None
    answer: str
    contexts: list[str]
    sources: list[Source]
    retrieval_metrics: dict
    response_metrics: dict
    rag_metrics: dict
    conversation_id: str
