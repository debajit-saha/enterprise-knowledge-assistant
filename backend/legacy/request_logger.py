import logging
import json
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware


logger = logging.getLogger("rag_observability")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


class RequestLoggingMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request, call_next):

        request_id = str(uuid.uuid4())

        # Share the ID with the endpoint
        request.state.request_id = request_id

        start_time = time.perf_counter()
        status_code = 500

        try:
            response = await call_next(request)
            status_code = response.status_code

        except Exception:
            logger.exception(json.dumps({
                "request_id": request_id,
                "method": request.method,
                "endpoint": request.url.path,
                "status_code": 500,
                "status": "ERROR"
            }))
            raise

        finally:
            duration_ms = round(
                (time.perf_counter() - start_time) * 1000, 2
            )

            if status_code >= 500:
                status = "ERROR"
            elif status_code >= 400:
                status = "CLIENT_ERROR"
            else:
                status = "SUCCESS"

            logger.info(json.dumps({
                "request_id": request_id,
                "method": request.method,
                "endpoint": request.url.path,
                "status_code": status_code,
                "duration_ms": duration_ms,
                "status": status
            }))

        response.headers["X-Request-ID"] = request_id

        return response