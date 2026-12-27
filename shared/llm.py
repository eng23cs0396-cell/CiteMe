"""Shared LLM helpers for agents (`groq` free tier via httpx, or `gemini` via google-genai)."""

from __future__ import annotations

import json
import re
import time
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
        max_tokens: int = 4096,
        json_mode: bool = False,
    ) -> None:
        settings = get_settings()
        key = api_key if api_key is not None else settings.groq_api_key
        if not key:
            raise ValueError("GROQ_API_KEY is missing. Set it in .env before live agent calls.")
        self._api_key = key
        self._model = model or settings.groq_model
        self._temperature = temperature
        self._timeout = timeout_seconds
        self._max_tokens = max_tokens
        self._json_mode = json_mode

    def generate(self, prompt: str) -> str:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload: dict = {
            "model": self._model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
        }
        if self._json_mode:
            payload["response_format"] = {"type": "json_object"}
        with httpx.Client(timeout=self._timeout) as client:
            for attempt in range(5):
                resp = client.post(GROQ_CHAT_ENDPOINT, headers=headers, json=payload)
                if resp.status_code == 429 and attempt < 4:
                    wait_s = float(resp.headers.get("retry-after", 0) or (8 * (attempt + 1)))
                    wait_s = max(2.0, min(wait_s + 1.0, 65.0))
                    print(f"  [Groq 429 rate limit] waiting {wait_s:.1f}s before retry {attempt + 1}/4...")
                    time.sleep(wait_s)
                    continue
                if resp.status_code >= 400:
                    raise httpx.HTTPStatusError(
                        f"Groq HTTP {resp.status_code}: {resp.text[:300]}",
                        request=resp.request,
                        response=resp,
                    )
                data = resp.json()
                break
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


def build_text_llm(*, temperature: float = 0.2, json_mode: bool = False) -> TextLLM:
    """Instantiate the configured LLM provider (`groq` or `gemini`)."""
    settings = get_settings()
    provider = settings.llm_provider.strip().lower()
    if provider == "groq":
        return GroqTextLLM(temperature=temperature, json_mode=json_mode)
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
    data = json.loads(text, strict=False)
    if not isinstance(data, dict):
        raise TypeError("Expected JSON object from LLM output.")
    return data
