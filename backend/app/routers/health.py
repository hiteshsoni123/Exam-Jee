from fastapi import APIRouter
from ..ai.ollama_provider import OllamaProvider
from ..config import settings
from ..ingestion.processors import HAVE_PYMUPDF

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def health():
    ollama = OllamaProvider()
    ollama_up = ollama.available()
    provider = settings.ai_provider
    if provider == "auto":
        provider = "ollama" if ollama_up else "mock (Ollama unreachable — demo fixtures active)"
    return {"status": "ok", "ai_provider": provider, "ollama_reachable": ollama_up,
            "vision_model": settings.vision_model, "text_model": settings.text_model,
            "pdf_support": HAVE_PYMUPDF}
