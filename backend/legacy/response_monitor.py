
import logging
import json
import time

logger = logging.getLogger("rag_observability")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


def monitor_response(response_func):

    async def wrapper(*args, **kwargs):

        start_time = time.perf_counter()

        try:
            response = await response_func(*args, **kwargs)

            latency_ms = round(
                (time.perf_counter() - start_time) * 1000, 2
            )

            answer = response.content

            usage = response.usage_metadata or {}

            input_tokens = usage.get("input_tokens", 0)
            output_tokens = usage.get("output_tokens", 0)
            total_tokens = usage.get("total_tokens", 0)

            logger.info(json.dumps({
                "event": "MODEL_RESPONSE",
                "response_latency_ms": latency_ms,
                "answer_length": len(answer),
                "empty_response": not bool(answer.strip()),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens,
                "status": "SUCCESS"
            }))

            return response

        except Exception as exc:

            logger.error(json.dumps({
                "event": "MODEL_RESPONSE",
                "status": "ERROR",
                "error_type": type(exc).__name__
            }))

            raise

    return wrapper
