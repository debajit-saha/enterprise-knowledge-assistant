import os
import json
import logging
import time

from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from openai import APIError, APITimeoutError, RateLimitError
import time
import json

from cost_calculator import calculate_cost
from request_logger import RequestLoggingMiddleware

load_dotenv()

app = FastAPI()

app.add_middleware(RequestLoggingMiddleware)

logger = logging.getLogger("rag_observability")

llm = ChatOpenAI(
    model=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    base_url=os.getenv("AZURE_OPENAI_ENDPOINT"),
    temperature=0
)


class AskRequest(BaseModel):
    question: str


@app.post("/ask")
async def ask(request: Request, body: AskRequest):

    request_id = request.state.request_id

    try:
        start_time = time.perf_counter()

        response = await llm.ainvoke(body.question)

        llm_latency_ms = round(
            (time.perf_counter() - start_time) * 1000, 2
        )

        usage = response.usage_metadata or {}

        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)
        total_tokens = usage.get("total_tokens", 0)

        cost = calculate_cost(input_tokens, output_tokens)

        logger.info(json.dumps({
            "request_id": request_id,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "estimated_cost_inr": cost["total_cost_inr"],
            "llm_latency_ms": llm_latency_ms,
            "status": "SUCCESS"
        }))

        return {
            "request_id": request_id,
            "answer": response.content,
            "usage": usage,
            "estimated_cost_inr": cost["total_cost_inr"],
            "llm_latency_ms": llm_latency_ms
        }

    except APITimeoutError:
        logger.error(json.dumps({
            "request_id": request_id,
            "error_type": "TIMEOUT",
            "status": "ERROR"
        }))

        raise HTTPException(
            status_code=504,
            detail="The AI service timed out."
        )

    except RateLimitError:
        logger.error(json.dumps({
            "request_id": request_id,
            "error_type": "RATE_LIMIT",
            "status": "ERROR"
        }))

        raise HTTPException(
            status_code=429,
            detail="AI service rate limit exceeded."
        )

    except APIError:
        logger.error(json.dumps({
            "request_id": request_id,
            "error_type": "AI_SERVICE_ERROR",
            "status": "ERROR"
        }))

        raise HTTPException(
            status_code=502,
            detail="The AI service returned an error."
        )

    except Exception as exc:
        logger.error(json.dumps({
            "request_id": request_id,
            "error_type": type(exc).__name__,
            "status": "ERROR"
        }))

        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred."
        )