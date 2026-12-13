
import logging
import json
import time
from functools import wraps

logger = logging.getLogger("rag_observability")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)



def monitor_retrieval(search_func):

    @wraps(search_func)
    async def wrapper(*args, **kwargs):

        start_time = time.perf_counter()
        department = kwargs.get("department", "NOT_SPECIFIED")

        try:
            results = await search_func(*args, **kwargs)

            latency_ms = round(
                (time.perf_counter() - start_time) * 1000, 2
            )

            scores = [
                result["score"]
                for result in results
                if "score" in result
            ]

            retrieved_count = len(results)

            average_score = (
                round(sum(scores) / len(scores), 3)
                if scores else None
            )

            logger.info(json.dumps({
                "event": "RETRIEVAL",
                "department_filter": department,
                "search_latency_ms": latency_ms,
                "retrieved_count": retrieved_count,
                "empty_results": retrieved_count == 0,
                "average_relevance_score": average_score,
                "status": "SUCCESS"
            }))

            return results

        except Exception as exc:

            latency_ms = round(
                (time.perf_counter() - start_time) * 1000, 2
            )

            logger.error(json.dumps({
                "event": "RETRIEVAL",
                "department_filter": department,
                "search_latency_ms": latency_ms,
                "status": "ERROR",
                "error_type": type(exc).__name__
            }))

            raise

    return wrapper
