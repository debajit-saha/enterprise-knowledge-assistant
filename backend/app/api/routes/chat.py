
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.api.dependencies import (
    get_rag_service,
    get_conversation_store,
)
from app.models.chat import ChatRequest, ChatResponse
from app.services.rag import RAGService
from app.services.conversation_store import ConversationStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    current_user: dict = Depends(get_current_user),
    rag_service: RAGService = Depends(get_rag_service),
    conversation_store: ConversationStore = Depends(get_conversation_store),
) -> ChatResponse:

    user_id = current_user["user_id"]

    # Scenario 1: Existing conversation
    if body.conversation_id:
        is_owner = await conversation_store.verify_ownership(
            user_id=user_id,
            conversation_id=body.conversation_id,
        )

        if not is_owner:
            raise HTTPException(
                status_code=403,
                detail="You do not have access to this conversation.",
            )

    # Scenario 2: New conversation or existing owned conversation
    result = await rag_service.ask(
        question=body.question,
        conversation_id=body.conversation_id,
        user_id=user_id,
    )

    # Save ownership for newly created conversations
    if not body.conversation_id:
        await conversation_store.create_conversation(
            user_id=user_id,
            conversation_id=result["conversation_id"],
        )

    else:
        await conversation_store.update_activity(
            user_id=user_id,
            conversation_id=body.conversation_id,
        )

    return ChatResponse(**result)
