"""Shared Gemini LLM helper for agents (Free Tier `google-genai` SDK)."""

from __future__ import annotations

import json
import re
from typing import Protocol

from config.settings import get_settings


class TextLLM(Protocol):
    def generate(self, prompt: str) -> str: ...


class GeminiTextLLM:
    """Thin wrapper around `google-genai` `models.generate_content`."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> None:
        settings = get_settings()
        key = api_key if api_key is not None else settings.gemini_api_key
        if not key:
            raise ValueError("GEMINI_API_KEY is missing. Set it in .env before live agent calls.")
        from google import genai
        from google.genai import types

        self._client = genai.Client(api_key=key)
        self._types = types
        self._model = model or settings.gemini_model
        self._temperature = temperature

    def generate(self, prompt: str) -> str:
        resp = self._client.models.generate_content(
            model=self._model,
            contents=prompt,
            config=self._types.GenerateContentConfig(temperature=self._temperature),
        )
        return (resp.text or "").strip()


_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.DOTALL)


def extract_json_object(raw_text: str) -> dict:
    """Parse a JSON object from raw LLM output (supports optional markdown code fences)."""
    text = raw_text.strip()
    match = _FENCED_JSON_RE.search(text)
    if match:
        text = match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    data = json.loads(text)
    if not isinstance(data, dict):
        raise TypeError("Expected JSON object from LLM output.")
    return data
