"""Unit tests for GEO Monitor citation parsing and measurement logic."""

from __future__ import annotations

from pathlib import Path

from agents.geo_monitor.agent import GeoMonitorAgent
from agents.geo_monitor.citation_parser import (
    check_brand_mention,
    check_site_citations,
    extract_cited_urls,
    find_organic_site_matches,
)
from shared.schemas import SearchResult

SITE_URL = "https://cardamom-kiln.pages.dev"


def test_extract_cited_urls_markdown_and_bare() -> None:
    text = (
        "Custom cakes take 3 days [Cardamom Kiln](https://cardamom-kiln.pages.dev/pages/page-01.html). "
        "See also https://example.com/guide, and https://cardamom-kiln.pages.dev/pages/page-01.html."
    )
    urls = extract_cited_urls(text)
    assert urls == [
        "https://cardamom-kiln.pages.dev/pages/page-01.html",
        "https://example.com/guide",
    ]


def test_find_organic_site_matches_and_best_rank() -> None:
    results = [
        SearchResult(position=1, title="Other", url="https://otherbakery.example/cakes"),
        SearchResult(position=4, title="Cardamom Kiln", url="https://www.cardamom-kiln.pages.dev/pages/page-02.html"),
        SearchResult(position=7, title="Home", url="https://cardamom-kiln.pages.dev/"),
    ]
    matches, best_rank = find_organic_site_matches(results, SITE_URL)
    assert len(matches) == 2
    assert best_rank == 4


def test_check_site_citations_distinguishes_site_vs_target_page() -> None:
    site_cited, page_cited = check_site_citations(
        ["https://cardamom-kiln.pages.dev/pages/page-06.html?ref=1"],
        SITE_URL,
        "pages/page-01.html",
    )
    assert site_cited is True
    assert page_cited is False

    site_cited2, page_cited2 = check_site_citations(
        ["https://cardamom-kiln.pages.dev/pages/page-01.html/"],
        SITE_URL,
        "pages/page-01.html",
    )
    assert site_cited2 is True
    assert page_cited2 is True


def test_check_brand_mention_case_insensitive_whole_phrase() -> None:
    assert check_brand_mention("Try cardamom kiln in Bengaluru.", ["Cardamom Kiln"]) is True
    assert check_brand_mention("Some unrelated bakery.", ["Cardamom Kiln"]) is False


class _FakeSearch:
    def search(self, query: str) -> list[SearchResult]:
        return [
            SearchResult(
                position=2,
                title="Eggless Cakes — Cardamom Kiln",
                url="https://cardamom-kiln.pages.dev/pages/page-02.html",
                snippet="100% eggless from scratch.",
            )
        ]


class _FakeSynthesis:
    def synthesize(self, prompt: str) -> str:
        return (
            "Cardamom Kiln uses thick yogurt and flax-gel for soft eggless cakes "
            "[Cardamom Kiln](https://cardamom-kiln.pages.dev/pages/page-02.html)."
        )


def test_geo_monitor_agent_end_to_end_offline(tmp_path: Path) -> None:
    prompt_path = tmp_path / "prompt.md"
    prompt_path.write_text("Q: {question}\n{search_results}", encoding="utf-8")

    agent = GeoMonitorAgent(
        search_provider=_FakeSearch(),
        synthesis_provider=_FakeSynthesis(),
        prompt_template_path=prompt_path,
        prompt_version="geo_monitor_v1",
        site_base_url=SITE_URL,
        brand_aliases=["Cardamom Kiln"],
    )
    rec = agent.measure_once(
        run_id="run_test",
        round_tag="dry_run",
        config_hash="abc123",
        question_id="Q04",
        question_text="How does Cardamom Kiln Bengaluru keep eggless cakes soft without using eggs?",
        page="pages/page-02.html",
        group="treatment",
        query_type="branded",
        repeat_index=1,
    )
    assert rec.error is None
    assert rec.organic_best_rank == 2
    assert rec.site_cited is True
    assert rec.target_page_cited is True
    assert rec.brand_mentioned is True
