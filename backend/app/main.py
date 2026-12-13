from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.chat import router as chat_router

app = FastAPI(
    title="Enterprise Knowledge Assistant API",
    description=(
        "A production-style RAG application powered by Azure AI Search "
        "and Azure AI Foundry."
    ),
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(chat_router)


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Liveness check; intentionally does not call Azure services."""
    return {"status": "healthy"}
