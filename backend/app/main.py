"""FastAPI application entrypoint for CloudEagle AI-Generated Integration Builder."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers.integrations import router as integrations_router

settings = get_settings()

app = FastAPI(
    title="CloudEagle AI-Generated Integration Builder",
    version="1.0.0",
    description="AI-powered SaaS connector synthesis with AST security scanning, dual-layer isolated sandbox, and tiered governance.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(integrations_router)


@app.get("/api/health")
def health_check() -> dict[str, object]:
    return {
        "status": "ok",
        "service": "cloudeagle-ai-integration-builder",
        "llm_configured": bool(settings.gemini_api_key.strip()),
        "llm_model": settings.llm_model,
    }
