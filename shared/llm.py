"""Shared LLM helpers for agents (`groq` free tier via httpx, or `gemini` via google-genai)."""

from __future__ import annotations

import json
import re
from typing import Protocol

import httpx

from config.settings import get_settings

GROQ_CHAT_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"


class TextLLM(Protocol):
    def generate(self, prompt: str) -> str: ...


class GroqTextLLM:
    """OpenAI-compatible client for Groq Free Tier chat completions."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        timeout_seconds: float = 60.0,
    ) -> None:
        settings = get_settings()
        key = api_key if api_key is not None else settings.groq_api_key
        if not key:
            raise ValueError("GROQ_API_KEY is missing. Set it in .env before live agent calls.")
        self._api_key = key
        self._model = model or settings.groq_model
        self._temperature = temperature
        self._timeout = timeout_seconds

    def generate(self, prompt: str) -> str:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self._temperature,
        }
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.post(GROQ_CHAT_ENDPOINT, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            return ""
        content = choices[0].get("message", {}).get("content", "")
        return str(content).strip()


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


def build_text_llm(*, temperature: float = 0.2) -> TextLLM:
    """Instantiate the configured LLM provider (`groq` or `gemini`)."""
    settings = get_settings()
    provider = settings.llm_provider.strip().lower()
    if provider == "groq":
        return GroqTextLLM(temperature=temperature)
    if provider == "gemini":
        return GeminiTextLLM(temperature=temperature)
    raise ValueError(f"Unsupported LLM_PROVIDER={settings.llm_provider!r}. Use 'groq' or 'gemini'.")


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
