"""P0 移植小工具测试：指纹、电话 pass2、相似度、封顶评分、冷却、DDG。"""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import respx

from signallens.caps import Cap, apply_caps
from signallens.config import Settings
from signallens.contacts import extract_contact_points, normalize_phone
from signallens.providers.base import FetchedDocument, RunContext
from signallens.providers.company_site import CompanySiteProvider
from signallens.providers.registry import ProviderBudget, run_search
from signallens.util.text_similarity import (
    dedupe_by_key,
    jaccard_similarity,
    shingles,
    token_signature,
)
from signallens.waterfall import ProviderHealth


def _settings(tmp_path, **kwargs) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path, **kwargs)


def test_phone_pass2_roundtrip():
    assert normalize_phone("021-12345678") == "+862112345678"
    assert normalize_phone("12345") is None


def test_generic_email_filter():
    doc = FetchedDocument(
        provider="demo", source_url="https://e.example/x", canonical_url="https://e.example/x",
        title="t", published_at=datetime.now(UTC),
        raw_excerpt="邮箱 info@example.com 与 buyer@example.com", metadata={"evidence_id": 1},
    )
    all_points = extract_contact_points(doc)
    filtered = extract_contact_points(doc, exclude_generic=True)
    assert len(all_points) == 2
    assert [p.value for p in filtered] == ["buyer@example.com"]


def test_new_fingerprints_case_insensitive(tmp_path):
    html = "<html><script src=\"https://js.hs-scripts.com/x.js\"></script></html>"
    with respx.mock:
        respx.get("https://example.com/robots.txt").mock(return_value=httpx.Response(200, text=""))
        respx.get("https://example.com/").mock(return_value=httpx.Response(200, text=html))
        doc = asyncio.run(
            CompanySiteProvider().fetch_document("https://example.com/", RunContext(), _settings(tmp_path, robots_unknown_policy="allow"))
        )
    assert "hubspot" in doc.metadata["technologies"]


def test_text_similarity_utils():
    assert token_signature("B A A") == "a b"
    kept, dropped = dedupe_by_key(["B A", "a b", "c"], key=token_signature)
    assert kept == ["B A", "c"] and dropped == 1
    assert shingles("abcde", 5) == {"abcde"}
    assert jaccard_similarity("hello world", "hello world") == 1.0
    assert jaccard_similarity("hello world", "goodbye world") < 1.0


def test_cap_scoring():
    score, limiting = apply_caps(92.0, [Cap("tier1", 45.0), Cap("tier2", 85.0)])
    assert score == 45.0 and limiting == "tier1"
    score2, limiting2 = apply_caps(60.0, [Cap("tier1", 45.0, triggered=False), Cap("tier2", 85.0)])
    assert score2 == 60.0 and limiting2 is None


def test_provider_health_cooldown():
    health = ProviderHealth()
    health.mark_rate_limited("x", 60)
    assert health.is_cooling("x") is True
    assert health.reason("x") == "rate_limit"
    health.reset("x")
    assert health.is_cooling("x") is False
    health.mark_error("x", 10)
    snapshot = health.to_dict()
    assert 0 < snapshot["x"]["remaining_seconds"] <= 10
    assert snapshot["x"]["reason"] == "error"
    health2 = ProviderHealth()
    health2.from_dict(snapshot)
    assert health2.is_cooling("x") is True


def test_ddg_provider_parses_and_unpack(tmp_path):
    html = """<html><body><div class=\"result\">
    <a class=\"result__a\" href=\"https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fpage\">标题</a>
    <a class=\"result__snippet\">摘要文本</a></div></body></html>"""
    with respx.mock:
        respx.get("https://html.duckduckgo.com/html/").mock(return_value=httpx.Response(200, text=html))
        hits = asyncio.run(
            run_search("duckduckgo_html", "关键词", RunContext(), _settings(tmp_path, allow_unreviewed_tier1=True), budget=ProviderBudget(max_queries=1))
        )
    assert len(hits) == 1
    assert hits[0].url == "https://example.com/page"
    assert hits[0].snippet == "摘要文本"


def test_ddg_degrades_when_unreviewed(tmp_path):
    ctx = RunContext()
    hits = asyncio.run(run_search("duckduckgo_html", "q", ctx, _settings(tmp_path)))
    assert hits == []
    assert ctx.warnings