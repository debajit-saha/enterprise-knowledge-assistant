import time
import json
import logging
from functools import wraps

logger = logging.getLogger("rag_observability")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


def monitor_tool(tool_name):

    def decorator(func):

        @wraps(func)
        async def wrapper(*args, **kwargs):

            start_time = time.perf_counter()
            status = "SUCCESS"
            error_type = None

            try:
                result = await func(*args, **kwargs)
                return result

            except Exception as exc:
                status = "ERROR"
                error_type = type(exc).__name__
                raise

            finally:
                latency_ms = round(
                    (time.perf_counter() - start_time) * 1000, 2
                )

                logger.info(json.dumps({
                    "tool_name": tool_name,
                    "tool_status": status,
                    "tool_latency_ms": latency_ms,
                    "error_type": error_type
                }))

        return wrapper

    return decorator
