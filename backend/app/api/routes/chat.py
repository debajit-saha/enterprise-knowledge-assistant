import logging

from fastapi import APIRouter, Depends, HTTPException
from openai import APIError, APITimeoutError, RateLimitError
from azure.core.exceptions import AzureError

from app.api.dependencies import get_rag_service
from app.models.chat import ChatRequest, ChatResponse
from app.services.rag import RAGService
from app.guardrails.input_validator import GuardrailViolation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    rag_service: RAGService = Depends(get_rag_service),
) -> ChatResponse:
    try:
        result = await rag_service.ask(
            question=body.question,
            conversation_id=body.conversation_id,
        )

        return ChatResponse(**result)

    except GuardrailViolation as exc:
        logger.warning("Application guardrail blocked a request: %s", exc)
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except APITimeoutError:
        logger.exception("Azure AI request timed out")
        raise HTTPException(
            status_code=504,
            detail="The Azure AI service timed out.",
        )

    except RateLimitError:
        logger.exception("Azure AI rate limit exceeded")
        raise HTTPException(
            status_code=429,
            detail="The Azure AI service rate limit was exceeded.",
        )

    except (APIError, AzureError):
        logger.exception("Azure service request failed")
        raise HTTPException(
            status_code=502,
            detail="An Azure service request failed.",
        )

    except Exception:
        logger.exception("Unexpected RAG request failure")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred.",
        )
