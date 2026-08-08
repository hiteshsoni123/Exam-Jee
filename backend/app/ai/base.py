"""Provider-agnostic AI interface.

Every AI call in the app goes through AIProvider.chat_json().
Swapping models/runtimes = config change only (see config.py).
"""
from __future__ import annotations
import abc
import base64
import json
import re
from typing import Any


class AIProvider(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def chat_json(self, *, model: str, system: str, user: str,
                  images: list[bytes] | None = None,
                  schema_hint: str = "") -> Any:
        """Send a chat request and return parsed JSON output."""

    @abc.abstractmethod
    def chat_text(self, *, model: str, system: str, user: str) -> str:
        """Plain text completion."""

    def available(self) -> bool:
        return True


def extract_json(text: str) -> Any:
    """Robustly pull a JSON object/array out of an LLM reply."""
    text = text.strip()
    # strip <think> blocks (deepseek-r1 etc.)
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    # strip code fences
    m = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # first { .. last } or [ .. ]
    for open_c, close_c in (("[", "]"), ("{", "}")):
        i, j = text.find(open_c), text.rfind(close_c)
        if i != -1 and j > i:
            try:
                return json.loads(text[i:j + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError(f"No JSON found in model output: {text[:300]}")


def b64(img: bytes) -> str:
    return base64.b64encode(img).decode()
