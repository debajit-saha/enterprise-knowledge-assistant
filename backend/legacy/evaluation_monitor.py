import logging
import json

logger = logging.getLogger("rag_observability")
logger.setLevel(logging.INFO)

# Configure console logging if no handler exists
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


def log_evaluation(request_id, evaluation):

    log_data = {
        "event": "RAG_EVALUATION",
        "request_id": request_id,
        "scores": evaluation,
        "status": "SUCCESS"
    }

    logger.info(json.dumps(log_data))

    return log_data
