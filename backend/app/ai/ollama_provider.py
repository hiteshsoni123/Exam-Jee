from __future__ import annotations
import httpx
from typing import Any
from .base import AIProvider, extract_json, b64
from ..config import settings


class OllamaProvider(AIProvider):
    name = "ollama"

    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.timeout = settings.ai_timeout_seconds

    def available(self) -> bool:
        try:
            r = httpx.get(f"{self.base_url}/api/tags", timeout=3)
            return r.status_code == 200
        except Exception:
            return False

    def _generate(self, model: str, system: str, user: str,
                  images: list[bytes] | None, fmt: str | None) -> str:
        payload: dict[str, Any] = {
            "model": model,
            "system": system,
            "prompt": user,
            "stream": False,
            "options": {"temperature": 0.2, "num_ctx": 8192},
        }
        if fmt:
            payload["format"] = fmt  # "json" → Ollama-enforced JSON output
        if images:
            payload["images"] = [b64(i) for i in images]
        r = httpx.post(f"{self.base_url}/api/generate", json=payload,
                       timeout=self.timeout)
        if r.status_code != 200:
            detail = ""
            try:
                detail = r.json().get("error", r.text[:200])
            except Exception:
                detail = r.text[:200]
            if "not found" in detail.lower():
                detail += f" — run:  ollama pull {model}"
            raise RuntimeError(f"Ollama error ({r.status_code}): {detail}")
        return r.json()["response"]

    def chat_json(self, *, model: str, system: str, user: str,
                  images: list[bytes] | None = None,
                  schema_hint: str = "") -> Any:
        prompt = user
        if schema_hint:
            prompt += f"\n\nRespond ONLY with JSON matching this shape:\n{schema_hint}"
        out = self._generate(model, system, prompt, images, "json")
        return extract_json(out)

    def chat_text(self, *, model: str, system: str, user: str) -> str:
        return self._generate(model, system, user, None, None)
