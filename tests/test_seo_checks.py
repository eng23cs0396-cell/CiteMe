"""Unit tests for Auditor deterministic SEO checks."""

from __future__ import annotations

from agents.auditor.agent import AuditorAgent
from agents.auditor.seo_checks import run_seo_checks
from config.settings import PROJECT_ROOT


def test_treatment_page_scores_lower_than_control_page() -> None:
    weak = (PROJECT_ROOT / "site/pages/page-01.html").read_text(encoding="utf-8")
    strong = (PROJECT_ROOT / "site/pages/page-06.html").read_text(encoding="utf-8")
    weak_res = run_seo_checks(weak)
    strong_res = run_seo_checks(strong)
    assert weak_res.score < strong_res.score
    assert weak_res.has_meta_description is False
    assert weak_res.has_h1 is False
    assert strong_res.has_meta_description is True
    assert strong_res.has_h1 is True


def test_seo_checks_flag_missing_demo_notice_and_valid_json_ld() -> None:
    html = """<!DOCTYPE html><html><head>
    <title>Custom Eggless Cake Guide for Bengaluru</title>
    <meta name="description" content="Complete factual guide covering sizes, timing, storage, and custom eggless flavours.">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="canonical" href="https://cardamom-kiln.pages.dev/pages/page-01.html">
    <script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage"}</script>
    </head><body><h1>Custom Cakes</h1><h2>Lead times</h2><a href="/">Home</a><a href="/x">X</a></body></html>"""
    res = run_seo_checks(html)
    assert res.has_json_ld is True
    assert res.has_demo_notice is False
    assert any("fictional-demo" in i for i in res.issues)


def test_auditor_agent_offline_fallback() -> None:
    html = (PROJECT_ROOT / "site/pages/page-01.html").read_text(encoding="utf-8")
    report = AuditorAgent(llm=None).audit(
        page="pages/page-01.html",
        page_html=html,
        questions=["How many days in advance should you order a custom celebration cake?"],
        fact_sheet_yaml="",
    )
    assert 0.0 <= report.seo_score <= 100.0
    assert 0.0 <= report.aeo_clarity_share <= 1.0
