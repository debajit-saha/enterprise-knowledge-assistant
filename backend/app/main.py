import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.chat import router as chat_router
from app.core.config import get_settings

settings = get_settings()

# Configure application logging
logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Enterprise Knowledge Assistant API",
    description=(
        "A production-style RAG application powered by Azure AI Search "
        "and Azure AI Foundry."
    ),
    version="0.2.0",
)

# Configure CORS using environment-specific settings
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# Register API routes
app.include_router(chat_router)


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Liveness check; intentionally does not call Azure services."""
    return {"status": "healthy"}


@app.on_event("startup")
async def startup_event() -> None:
    logger.info(
        "Enterprise Knowledge Assistant started. Environment: %s",
        settings.app_env,
    )


@app.on_event("shutdown")
async def shutdown_event() -> None:
    logger.info("Enterprise Knowledge Assistant shutting down.")
