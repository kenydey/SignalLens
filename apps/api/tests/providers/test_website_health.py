"""website_health AEO 健康检查：离线 fixture 测试（不访问真实网络）。"""
import asyncio
import hashlib
from datetime import UTC

import httpx
import respx

from signallens.config import Settings
from signallens.providers.website_health import run_health_check

URL = "https://example.com/"
ROBOTS_URL = "https://example.com/robots.txt"
SITEMAP_URL = "https://example.com/sitemap.xml"

ROBOTS_ALLOW = "User-agent: *\nDisallow:\n"
ROBOTS_BLOCK_ALL = "User-agent: *\nDisallow: /\n"
ROBOTS_BLOCK_AI = (
    "User-agent: *\n"
    "Disallow:\n"
    "\n"
    "User-agent: gptbot\n"
    "Disallow: /\n"
    "\n"
    "User-agent: claudebot\n"
    "Disallow: /\n"
    "User-agent: claude-web\n"
    "Disallow: /\n"
    "User-agent: anthropic-ai\n"
    "Disallow: /\n"
    "\n"
    "User-agent: perplexitybot\n"
    "Disallow: /\n"
    "\n"
    "User-agent: ccbot\n"
    "Disallow: /\n"
)
SITEMAP_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    "<url><loc>https://example.com/</loc></url></urlset>"
)
FILLER = "analytics content marketing platform " * 130

ORG_JSONLD = (
    '{"@context": "https://schema.org", "@graph": ['
    '{"@type": "Organization", "name": "Acme Analytics", "url": "https://example.com", '
    '"logo": "https://example.com/logo.png", "description": "Enterprise AEO tools.", '
    '"sameAs": ["https://linkedin.com/company/acme", "https://twitter.com/acme", '
    '"https://github.com/acme"], "address": {"@type": "PostalAddress", '
    '"streetAddress": "1 Main St"}, "contactPoint": {"@type": "ContactPoint", '
    '"telephone": "+1-555-123-4567"}, "foundingDate": "2020-01-01", '
    '"founder": {"@type": "Person", "name": "Jane Doe"}}, '
    '{"@type": "WebSite", "name": "Acme Analytics", "url": "https://example.com"}, '
    '{"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": "What is AEO?"}]}, '
    '{"@type": "Article", "headline": "AEO Guide", "author": {"@type": "Person", '
    '"name": "Jane Doe"}, "datePublished": "2026-01-01", "dateModified": "2026-06-01"}]}'
)

ORG_MINIMAL_JSONLD = '{"@type": "Organization", "name": "Acme", "url": "https://example.com"}'

DEFAULT_TITLE = "Acme Analytics - AEO Optimized Business Website"
DEFAULT_DESC = (
    "Acme Analytics provides enterprise-grade AEO optimization tools, analytics dashboards, "
    "and consulting for marketing teams worldwide."
)

GOOD_HTML = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{DEFAULT_TITLE}</title>
<meta name="description" content="{DEFAULT_DESC}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="https://example.com/">
<link rel="alternate" hreflang="en" href="https://example.com/">
<link rel="alternate" hreflang="x-default" href="https://example.com/">
<script type="application/ld+json">
{ORG_JSONLD}
</script>
</head>
<body>
<h1>Acme Analytics Platform</h1>
<h2>Features</h2>
<p>Real-time dashboards and alerts.</p>
<h2>Pricing</h2>
<h3>Starter</h3>
<p>Contact: contact@example.com, phone: +1 (555) 123-4567, 1 Main Street, Suite 100</p>
<img src="/hero.png" alt="Acme dashboard screenshot">
<a href="/about">About</a>
<a href="/features">Features</a>
<a href="/pricing">Pricing</a>
<a href="/contact">Contact</a>
<a href="https://linkedin.com/company/acme">LinkedIn</a>
<a href="https://twitter.com/acme">Twitter</a>
<p>{FILLER}</p>
</body>
</html>
"""


def _settings(tmp_path, **kwargs) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path, **kwargs)


def test_perfect_page_scores_100(tmp_path):
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_ALLOW))
        respx.get(URL).mock(return_value=httpx.Response(200, text=GOOD_HTML))
        respx.get(SITEMAP_URL).mock(return_value=httpx.Response(200, text=SITEMAP_XML))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    assert result["score"] == 100.0
    assert result["grade"] == "A+"
    assert result["max_score"] == 100.0
    assert result["checks_passed"] == 29
    assert result["checks_failed"] == 0
    assert result["issues"] == []
    assert result["fetch_time_ms"] >= 0
    assert result["tier_details"]["tier0"]["passed"] is True
    assert result["tier_details"]["tier1"]["passed"] is True
    assert result["tier_details"]["tier2"]["passed"] is True


def test_all_ai_crawlers_blocked_caps_10(tmp_path):
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_BLOCK_AI))
        respx.get(URL).mock(return_value=httpx.Response(200, text=GOOD_HTML))
        respx.get(SITEMAP_URL).mock(return_value=httpx.Response(200, text=SITEMAP_XML))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    assert result["score"] == 10.0
    assert result["grade"] == "F"
    assert result["tier_details"]["tier0"]["passed"] is False
    assert result["tier_details"]["tier0"]["cap"] == 10
    failed = {issue["check"] for issue in result["issues"]}
    assert {
        "gptbot_access",
        "claude_access",
        "perplexitybot_access",
        "ccbot_access",
    } <= failed


def test_noindex_meta_caps_5(tmp_path):
    html = GOOD_HTML.replace(
        '<meta name="viewport"',
        '<meta name="robots" content="noindex, nofollow">\n<meta name="viewport"',
        1,
    )
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_ALLOW))
        respx.get(URL).mock(return_value=httpx.Response(200, text=html))
        respx.get(SITEMAP_URL).mock(return_value=httpx.Response(200, text=SITEMAP_XML))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    assert result["score"] == 5.0
    assert result["grade"] == "F"
    assert result["tier_details"]["tier0"]["cap"] == 5


def test_missing_org_schema_caps_45(tmp_path):
    html = GOOD_HTML.replace(f'<script type="application/ld+json">\n{ORG_JSONLD}\n</script>', "")
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_ALLOW))
        respx.get(URL).mock(return_value=httpx.Response(200, text=html))
        respx.get(SITEMAP_URL).mock(return_value=httpx.Response(200, text=SITEMAP_XML))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    assert result["score"] == 45.0
    assert result["grade"] == "C"
    assert result["tier_details"]["tier1"]["passed"] is False
    assert result["tier_details"]["tier1"]["cap"] == 45


def test_missing_title_caps_55(tmp_path):
    html = GOOD_HTML.replace(f"<title>{DEFAULT_TITLE}</title>\n", "")
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_ALLOW))
        respx.get(URL).mock(return_value=httpx.Response(200, text=html))
        respx.get(SITEMAP_URL).mock(return_value=httpx.Response(200, text=SITEMAP_XML))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    assert result["score"] == 55.0
    assert result["tier_details"]["tier1"]["cap"] == 55


def test_tier2_caps_75_for_incomplete_org_and_no_sameas(tmp_path):
    html = GOOD_HTML.replace(ORG_JSONLD, ORG_MINIMAL_JSONLD)
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_ALLOW))
        respx.get(URL).mock(return_value=httpx.Response(200, text=html))
        respx.get(SITEMAP_URL).mock(return_value=httpx.Response(200, text=SITEMAP_XML))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    assert result["score"] == 75.0
    assert result["tier_details"]["tier2"]["passed"] is False
    assert result["tier_details"]["tier2"]["cap"] == 75


def test_robots_gate_blocks_fetch(tmp_path):
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_BLOCK_ALL))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    assert result["score"] == 0.0
    assert result["grade"] == "F"
    assert result["checks_passed"] == 0
    assert result["checks_failed"] == 29
    assert result["issues"][0]["code"] == "robots_blocked"


def test_homepage_fetch_failure_returns_zero(tmp_path):
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_ALLOW))
        respx.get(URL).mock(return_value=httpx.Response(404))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    assert result["score"] == 0.0
    assert result["grade"] == "F"
    assert result["checks_failed"] == 29
    assert result["issues"][0]["check"] == "fetch"


def test_robots_unavailable_deny_blocks(tmp_path):
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(404))
        result = asyncio.run(
            run_health_check(URL, _settings(tmp_path, robots_unknown_policy="deny"))
        )
    assert result["score"] == 0.0
    assert result["issues"][0]["code"] == "robots_blocked"


def test_robots_unavailable_allow_continues(tmp_path):
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(404))
        respx.get(URL).mock(return_value=httpx.Response(200, text=GOOD_HTML))
        respx.get(SITEMAP_URL).mock(return_value=httpx.Response(200, text=SITEMAP_XML))
        result = asyncio.run(
            run_health_check(URL, _settings(tmp_path, robots_unknown_policy="allow"))
        )
    assert result["score"] == 100.0
    assert result["grade"] == "A+"


def test_evidence_shape_and_hashes(tmp_path):
    with respx.mock:
        respx.get(ROBOTS_URL).mock(return_value=httpx.Response(200, text=ROBOTS_ALLOW))
        respx.get(URL).mock(return_value=httpx.Response(200, text=GOOD_HTML))
        respx.get(SITEMAP_URL).mock(return_value=httpx.Response(200, text=SITEMAP_XML))
        result = asyncio.run(run_health_check(URL, _settings(tmp_path)))
    evidence = result["evidence"]
    assert len(evidence) == 29
    expected_keys = {"check", "severity", "source_url", "fetched_at", "content_hash", "raw_excerpt"}
    for entry in evidence:
        assert set(entry) == expected_keys
        assert entry["content_hash"]
        assert entry["fetched_at"].tzinfo == UTC
        assert isinstance(entry["raw_excerpt"], str)
    by_check = {entry["check"]: entry for entry in evidence}
    assert by_check["title_tag"]["source_url"] == URL
    assert by_check["title_tag"]["content_hash"] == hashlib.sha256(GOOD_HTML.encode()).hexdigest()
    assert "Acme Analytics" in by_check["title_tag"]["raw_excerpt"]
    assert by_check["gptbot_access"]["source_url"] == ROBOTS_URL
    assert (
        by_check["gptbot_access"]["content_hash"]
        == hashlib.sha256(ROBOTS_ALLOW.encode()).hexdigest()
    )
    assert by_check["sitemap_xml"]["source_url"] == SITEMAP_URL
    assert (
        by_check["sitemap_xml"]["content_hash"]
        == hashlib.sha256(SITEMAP_XML.encode()).hexdigest()
    )
