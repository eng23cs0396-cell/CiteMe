"""Search (Serper.dev) and synthesis (Gemini API Free Tier) providers."""

from __future__ import annotations

from typing import Protocol

import httpx

from shared.schemas import SearchResult

SERPER_ENDPOINT = "https://google.serper.dev/search"


class SearchProvider(Protocol):
    def search(self, query: str) -> list[SearchResult]: ...


class SynthesisProvider(Protocol):
    def synthesize(self, prompt: str) -> str: ...


class SerperSearchProvider:
    """Queries Serper.dev (Google Search JSON API — 2,500 free queries, no card)."""

    def __init__(
        self,
        api_key: str,
        gl: str = "in",
        hl: str = "en",
        num_results: int = 10,
        timeout_seconds: float = 20.0,
    ) -> None:
        if not api_key:
            raise ValueError("SERPER_API_KEY is missing. Set it in .env before running live queries.")
        self._api_key = api_key
        self._gl = gl
        self._hl = hl
        self._num_results = num_results
        self._timeout = timeout_seconds

    def search(self, query: str) -> list[SearchResult]:
        headers = {"X-API-KEY": self._api_key, "Content-Type": "application/json"}
        payload = {"q": query, "gl": self._gl, "hl": self._hl, "num": self._num_results}
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.post(SERPER_ENDPOINT, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        results: list[SearchResult] = []
        for idx, item in enumerate(data.get("organic", []), start=1):
            url = item.get("link", "")
            if not url:
                continue
            results.append(
                SearchResult(
                    position=int(item.get("position", idx)),
                    title=str(item.get("title", "")).strip(),
                    url=str(url).strip(),
                    snippet=str(item.get("snippet", "")).strip(),
                )
            )
        return results


class GroqSynthesisProvider:
    """Synthesizes cited answers using Groq Free Tier (OpenAI-compatible REST)."""

    def __init__(
        self,
        api_key: str,
        model: str = "openai/gpt-oss-20b",
        temperature: float = 0.2,
    ) -> None:
        from shared.llm import GroqTextLLM

        self._llm = GroqTextLLM(api_key=api_key, model=model, temperature=temperature)

    def synthesize(self, prompt: str) -> str:
        return self._llm.generate(prompt)


class GeminiSynthesisProvider:
    """Synthesizes cited answers using the Gemini API Free Tier (`google-genai` SDK)."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        temperature: float = 0.2,
    ) -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing. Set it in .env before running live queries.")
        from google import genai
        from google.genai import types

        self._client = genai.Client(api_key=api_key)
        self._types = types
        self._model = model
        self._temperature = temperature

    def synthesize(self, prompt: str) -> str:
        response = self._client.models.generate_content(
            model=self._model,
            contents=prompt,
            config=self._types.GenerateContentConfig(temperature=self._temperature),
        )
        return (response.text or "").strip()
