"""GEO Monitor agent: runs web search + cited answer synthesis + citation parsing."""

from __future__ import annotations

import time
from pathlib import Path

from agents.geo_monitor.citation_parser import (
    check_brand_mention,
    check_site_citations,
    extract_cited_urls,
    find_organic_site_matches,
)
from agents.geo_monitor.providers import SearchProvider, SynthesisProvider
from shared.schemas import CitationRecord, SearchResult


def format_search_results_for_prompt(search_results: list[SearchResult]) -> str:
    if not search_results:
        return "(No web search results returned.)"
    lines = []
    for item in search_results:
        lines.append(
            f"{item.position}. {item.title}\n"
            f"   URL: {item.url}\n"
            f"   Snippet: {item.snippet}"
        )
    return "\n".join(lines)


class GeoMonitorAgent:
    """Runs one consistent Serper + Gemini citation-measurement probe."""

    def __init__(
        self,
        search_provider: SearchProvider,
        synthesis_provider: SynthesisProvider,
        prompt_template_path: Path,
        prompt_version: str,
        site_base_url: str,
        brand_aliases: list[str],
        search_provider_name: str = "serper",
        synthesis_model: str = "gemini-2.5-flash",
    ) -> None:
        self._search = search_provider
        self._synthesis = synthesis_provider
        self._prompt_template = prompt_template_path.read_text(encoding="utf-8")
        self._prompt_version = prompt_version
        self._site_base_url = site_base_url
        self._brand_aliases = brand_aliases
        self._search_provider_name = search_provider_name
        self._synthesis_model = synthesis_model

    def measure_once(
        self,
        *,
        run_id: str,
        round_tag: str,
        config_hash: str,
        question_id: str,
        question_text: str,
        page: str,
        group: str,
        query_type: str,
        repeat_index: int,
    ) -> CitationRecord:
        started = time.perf_counter()
        search_results: list[SearchResult] = []
        answer_text = ""
        error: str | None = None

        try:
            search_results = self._search.search(question_text)
            formatted = format_search_results_for_prompt(search_results)
            prompt = self._prompt_template.format(
                question=question_text,
                search_results=formatted,
            )
            answer_text = self._synthesis.synthesize(prompt)
        except Exception as exc:  # noqa: BLE001 - capture per-call failures inside batch JSONL
            error = f"{type(exc).__name__}: {exc}"

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        organic_urls, best_rank = find_organic_site_matches(search_results, self._site_base_url)
        cited_urls = extract_cited_urls(answer_text)
        site_cited, target_page_cited = check_site_citations(
            cited_urls, self._site_base_url, page
        )
        brand_mentioned = check_brand_mention(answer_text, self._brand_aliases)

        return CitationRecord(
            run_id=run_id,
            round_tag=round_tag,
            config_hash=config_hash,
            question_id=question_id,
            question_text=question_text,
            page=page,
            group=group,  # type: ignore[arg-type]
            query_type=query_type,  # type: ignore[arg-type]
            repeat_index=repeat_index,
            search_provider=self._search_provider_name,
            synthesis_model=self._synthesis_model,
            prompt_version=self._prompt_version,
            search_results=search_results,
            organic_target_urls=organic_urls,
            organic_best_rank=best_rank,
            answer_text=answer_text,
            cited_urls=cited_urls,
            site_cited=site_cited,
            target_page_cited=target_page_cited,
            brand_mentioned=brand_mentioned,
            latency_ms=elapsed_ms,
            error=error,
        )
