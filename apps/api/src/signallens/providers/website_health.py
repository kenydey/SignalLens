# Ported from opengtm (MIT License, Copyright (c) 2026 Federico De Ponte), adapted for SignalLens
"""AEO 站点健康检查：29 项检查（技术/结构化数据/AI 爬虫/权威信号）+ 分层封顶评分。

分层封顶评分（照 opengtm 算法）：
  Tier0（AI 爬虫访问）：4/4 被封 -> 10；3/4 被封 -> 25；noindex -> 5；
  Tier1（基础要素）：缺 Organization schema -> 45；缺 title/HTTPS -> 55；
  Tier2（schema 质量）：75 / 85 / 90 / 95；
  最终分 = min(各层 cap, 基础分)，基础分 = Σ(severity 值 × impact) / Σimpact。

抓取复用 HttpFetcher（SSRF 校验/重试/缓存/限速）与 robots.py（门禁 + 规则解析），
抓取失败返回 score=0 / F 且全部检查计为 fail。
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from signallens.providers.base import ProviderError
from signallens.providers.http_client import HttpFetcher
from signallens.providers.robots import (
    check_robots_allowed,
    is_path_allowed,
    parse_robots_rules,
    robots_key,
)

MAX_SCORE = 100.0
TOTAL_CHECKS = 29

# severity -> 基础分系数（pass 全得，error 全失）
SEVERITY_VALUE: dict[str, float] = {"pass": 1.0, "notice": 0.7, "warning": 0.3, "error": 0.0}

# AI 爬虫检查：check 名 / 判定 UA 组（全部允许才算通过）/ 封禁 severity / impact
CRAWLER_CHECKS: list[tuple[str, tuple[str, ...], str, int]] = [
    ("gptbot_access", ("gptbot",), "error", 8),
    ("claude_access", ("claudebot", "claude-web", "anthropic-ai"), "warning", 5),
    ("perplexitybot_access", ("perplexitybot",), "warning", 5),
    ("ccbot_access", ("ccbot",), "notice", 4),
]
CRAWLER_NAMES = frozenset(name for name, _, _, _ in CRAWLER_CHECKS)
CRAWLER_LABELS: dict[str, str] = {
    "gptbot_access": "GPTBot (OpenAI)",
    "claude_access": "ClaudeBot (Anthropic)",
    "perplexitybot_access": "PerplexityBot",
    "ccbot_access": "CCBot (Common Crawl)",
}

ORG_SCHEMA_TYPES = ("Organization", "LocalBusiness", "Corporation", "Company")
CONTENT_SCHEMA_TYPES = ("HowTo", "Article", "BlogPosting", "NewsArticle", "TechArticle")
SCHEMA_REQUIRED_FIELDS: dict[str, list[str]] = {
    "Organization": ["name", "url"],
    "LocalBusiness": ["name", "address"],
    "Article": ["headline", "author", "datePublished"],
    "BlogPosting": ["headline", "author", "datePublished"],
    "NewsArticle": ["headline", "author", "datePublished"],
    "Product": ["name"],
    "FAQPage": ["mainEntity"],
    "HowTo": ["name", "step"],
    "Recipe": ["name", "recipeIngredient", "recipeInstructions"],
    "Event": ["name", "startDate", "location"],
    "Person": ["name"],
    "WebPage": ["name"],
    "WebSite": ["name", "url"],
}

ABOUT_PATTERNS = [
    r"/about($|/|-us|_us)",
    r"/company($|/)",
    r"/who-we-are",
    r"/our-story",
    r"/ueber-uns",
    r"/wir-sind",
]
CONTACT_PATTERNS = [r"/contact($|/|-us)", r"/kontakt", r"/get-in-touch"]
SOCIAL_PATTERNS: dict[str, str] = {
    "linkedin": r"linkedin\.com",
    "twitter": r"(twitter\.com|x\.com)",
    "facebook": r"facebook\.com",
    "instagram": r"instagram\.com",
    "youtube": r"youtube\.com",
    "github": r"github\.com",
    "tiktok": r"tiktok\.com",
}
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RES = [
    re.compile(r"(?:tel|phone|call|fax|mobile)[\s:]+[\+\d\s\-\(\)\.]{10,}", re.IGNORECASE),
    re.compile(r"\+\d{1,3}[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{3,4}[\s\-]?\d{3,4}"),
    re.compile(r"(?:1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}"),
]
ADDRESS_RES = [
    re.compile(
        r"\d+\s+[\w\s]+(?:street|st|avenue|ave|road|rd|boulevard|blvd|lane|ln|way|drive|dr)\b",
        re.IGNORECASE,
    ),
    re.compile(r"(?:floor|suite|ste|unit)\s*#?\s*\d+", re.IGNORECASE),
    re.compile(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b"),
    re.compile(r"\b\d{5}\s+[A-Za-z]+\b"),
]


@dataclass
class _PageSnapshot:
    """健康检查用到的三份原始响应文本（用于证据 raw_excerpt / content_hash）。"""

    html: str = ""
    robots_txt: str = ""
    sitemap_txt: str = ""
    soup: BeautifulSoup | None = None
    text: str = ""
    url: str = ""


def _issue(
    check: str,
    category: str,
    passed: bool,
    severity: str,
    message: str,
    recommendation: str,
    impact: int,
) -> dict[str, Any]:
    """构造单条检查结果。"""
    return {
        "check": check,
        "category": category,
        "passed": passed,
        "severity": severity,
        "message": message,
        "recommendation": recommendation,
        "score_impact": impact,
    }


def _normalize_url(url: str) -> str:
    """canonical 归一化：去尾斜杠、小写、http->https。"""
    return url.rstrip("/").lower().replace("http://", "https://")


def _crawler_allowed(robots_txt: str, agents: tuple[str, ...]) -> bool:
    """UA 组全部允许（wildcard + 专属规则最长前缀匹配）才算允许。"""
    return all(
        is_path_allowed("/", *parse_robots_rules(robots_txt, user_agent=agent))
        for agent in agents
    )


def _run_crawler_checks(robots_txt: str) -> list[dict[str, Any]]:
    """4 项 AI 爬虫 robots 检查（支持 * 通配）。"""
    issues: list[dict[str, Any]] = []
    for check, agents, blocked_severity, impact in CRAWLER_CHECKS:
        allowed = _crawler_allowed(robots_txt, agents)
        label = CRAWLER_LABELS[check]
        if allowed:
            issues.append(_issue(check, "aeo_crawler", True, "pass",
                                 f"{label} is allowed", "", impact))
            continue
        recommendation = {
            "gptbot_access": "Remove 'Disallow: /' for GPTBot to ensure visibility in ChatGPT",
            "claude_access": "Remove blocks for ClaudeBot, Claude-Web, and Anthropic-AI",
            "perplexitybot_access": "Remove 'Disallow: /' for PerplexityBot",
            "ccbot_access": "Consider allowing CCBot - Common Crawl data trains many LLMs",
        }[check]
        issues.append(_issue(check, "aeo_crawler", False, blocked_severity,
                             f"{label} is blocked in robots.txt", recommendation, impact))
    return issues


def _is_internal_link(href: str, domain: str) -> bool:
    """判定链接是否站内（相对路径/#锚点/同域名）。"""
    if not href:
        return False
    if href.startswith(("javascript:", "mailto:", "tel:", "data:")):
        return False
    if href.startswith("#"):
        return True
    if href.startswith("/") and not href.startswith("//"):
        return True
    parsed = urlparse(href)
    if not parsed.netloc:
        return True
    return domain in parsed.netloc or parsed.netloc in domain


def _run_technical_checks(
    soup: BeautifulSoup,
    final_url: str,
    *,
    sitemap_found: bool,
    response_time_ms: int,
) -> list[dict[str, Any]]:
    """16 项技术检查。"""
    issues: list[dict[str, Any]] = []

    # 1. title 30-65 字符
    title_tag = soup.find("title")
    title_text = title_tag.get_text(strip=True) if title_tag else ""
    title_len = len(title_text)
    if not title_text:
        issues.append(_issue("title_tag", "technical", False, "error", "Missing title tag",
                             "Add a descriptive title tag (30-65 characters)", 10))
    elif title_len < 30:
        issues.append(_issue("title_tag", "technical", False, "warning",
                             f"Title too short ({title_len} chars)",
                             "Expand title to 30-65 characters for better visibility", 10))
    elif title_len > 65:
        issues.append(_issue("title_tag", "technical", False, "warning",
                             f"Title too long ({title_len} chars)",
                             "Shorten title to 30-65 characters to avoid truncation", 10))
    else:
        issues.append(_issue("title_tag", "technical", True, "pass",
                             f"Good title length ({title_len} chars)", "", 10))

    # 2. meta description 120-160 字符
    meta_tag = soup.find("meta", attrs={"name": "description"})
    meta_text = str(meta_tag.get("content", "")).strip() if meta_tag else ""
    meta_len = len(meta_text)
    if not meta_text:
        issues.append(_issue("meta_description", "technical", False, "error",
                             "Missing meta description",
                             "Add a meta description (120-160 characters)", 10))
    elif meta_len < 120:
        issues.append(_issue("meta_description", "technical", False, "warning",
                             f"Meta description too short ({meta_len} chars)",
                             "Expand to 120-160 characters for better SERP display", 10))
    elif meta_len > 160:
        issues.append(_issue("meta_description", "technical", False, "warning",
                             f"Meta description too long ({meta_len} chars)",
                             "Shorten to 120-160 characters to avoid truncation", 10))
    else:
        issues.append(_issue("meta_description", "technical", True, "pass",
                             f"Good meta description ({meta_len} chars)", "", 10))

    # 3. H1 唯一
    h1_tags = soup.find_all("h1")
    h1_count = len(h1_tags)
    if h1_count == 0:
        issues.append(_issue("h1_tag", "technical", False, "error", "No H1 tag found",
                             "Add exactly one H1 tag to clearly define page topic", 10))
    elif h1_count > 1:
        issues.append(_issue("h1_tag", "technical", False, "warning",
                             f"Multiple H1 tags ({h1_count})",
                             "Use only one H1 tag per page for clarity", 10))
    else:
        h1_text = h1_tags[0].get_text(strip=True)[:50]
        issues.append(_issue("h1_tag", "technical", True, "pass",
                             f'Single H1 tag: "{h1_text}..."', "", 10))

    # 4. 标题层级
    h2_count = len(soup.find_all("h2"))
    h3_count = len(soup.find_all("h3"))
    h4_count = len(soup.find_all("h4"))
    if h2_count == 0:
        issues.append(_issue("heading_structure", "technical", False, "warning",
                             "No H2 tags found", "Add H2 tags to structure your content", 5))
    else:
        issues.append(_issue("heading_structure", "technical", True, "pass",
                             f"Good structure: {h1_count} H1, {h2_count} H2, "
                             f"{h3_count} H3, {h4_count} H4", "", 5))

    # 5. 图片 alt 覆盖率（error/warning/notice 三档）
    images = soup.find_all("img")
    total_images = len(images)
    with_alt_attr = len([img for img in images if img.get("alt") is not None])
    with_descriptive_alt = len([img for img in images if img.get("alt")])
    without_alt = total_images - with_alt_attr
    if total_images == 0:
        issues.append(_issue("image_alt_text", "technical", True, "pass",
                             "No images on page", "", 10))
    elif without_alt > 0:
        alt_pct = (with_alt_attr / total_images) * 100
        issues.append(_issue("image_alt_text", "technical", False, "error",
                             f"{without_alt}/{total_images} images missing alt attribute "
                             f"({alt_pct:.0f}% have alt)",
                             f"Add alt attribute to all {without_alt} images", 10))
    elif with_descriptive_alt == 0:
        issues.append(_issue("image_alt_text", "technical", False, "warning",
                             f'All {total_images} images have empty alt="" (no descriptive text)',
                             "Add descriptive alt text to content images", 10))
    elif with_descriptive_alt < total_images * 0.5:
        desc_pct = (with_descriptive_alt / total_images) * 100
        issues.append(_issue("image_alt_text", "technical", False, "notice",
                             f"Only {with_descriptive_alt}/{total_images} images have "
                             f"descriptive alt text ({desc_pct:.0f}%)",
                             "Add descriptive alt text to more images", 10))
    else:
        desc_pct = (with_descriptive_alt / total_images) * 100
        issues.append(_issue("image_alt_text", "technical", True, "pass",
                             f"{with_descriptive_alt}/{total_images} images have descriptive "
                             f"alt text ({desc_pct:.0f}%)", "", 10))

    # 6. viewport
    viewport = soup.find("meta", attrs={"name": "viewport"})
    if not viewport:
        issues.append(_issue(
            "mobile_viewport",
            "technical",
            False,
            "error",
            "No viewport meta tag",
            'Add <meta name="viewport" content="width=device-width, initial-scale=1">',
            10,
        ))
    elif "width=device-width" in viewport.get("content", ""):
        issues.append(_issue("mobile_viewport", "technical", True, "pass",
                             "Viewport configured correctly", "", 10))
    else:
        issues.append(_issue("mobile_viewport", "technical", False, "warning",
                             "Viewport tag present but not optimal",
                             "Update viewport to include width=device-width", 10))

    # 7. JSON-LD 存在
    schema_scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
    schema_count = len(schema_scripts)
    if schema_count == 0:
        issues.append(_issue("structured_data_presence", "technical", False, "warning",
                             "No structured data (schema.org) found",
                             "Add JSON-LD structured data to help AI understand your content",
                             10))
    else:
        issues.append(_issue("structured_data_presence", "technical", True, "pass",
                             f"{schema_count} structured data blocks found", "", 10))

    # 8. HTTPS
    is_https = final_url.startswith("https://")
    issues.append(_issue("https", "technical", is_https, "pass" if is_https else "error",
                         "Site using HTTPS" if is_https else "Site not using HTTPS",
                         "" if is_https else "Enable HTTPS for security and SEO benefits", 10))

    # 9. canonical 自指（归一化比较）
    canonical = soup.find("link", attrs={"rel": "canonical"})
    if not canonical:
        issues.append(_issue("canonical_tag", "technical", False, "notice", "No canonical tag",
                             "Add canonical tag to prevent duplicate content issues", 5))
    else:
        canonical_href = canonical.get("href", "").strip()
        if not canonical_href:
            issues.append(_issue("canonical_tag", "technical", False, "warning",
                                 "Canonical tag has empty href",
                                 "Set canonical href to the preferred URL", 5))
        elif _normalize_url(canonical_href) == _normalize_url(final_url):
            issues.append(_issue("canonical_tag", "technical", True, "pass",
                                 "Canonical tag is self-referencing (correct)", "", 5))
        else:
            short = canonical_href[:60] + ("..." if len(canonical_href) > 60 else "")
            issues.append(_issue("canonical_tag", "technical", False, "notice",
                                 f"Canonical points to different URL: {short}",
                                 "Verify canonical URL is correct", 5))

    # 10. robots meta noindex/nofollow
    robots_meta = soup.find("meta", attrs={"name": "robots"})
    googlebot_meta = soup.find("meta", attrs={"name": "googlebot"})
    noindex_found = False
    nofollow_found = False
    for meta in (robots_meta, googlebot_meta):
        if meta is None:
            continue
        content = (meta.get("content") or "").lower()
        if "noindex" in content:
            noindex_found = True
        if "nofollow" in content:
            nofollow_found = True
    if noindex_found:
        issues.append(_issue("robots_meta", "technical", False, "error",
                             "Page has noindex directive - blocked from search engines",
                             "Remove noindex directive if this page should be indexed", 15))
    elif nofollow_found:
        issues.append(_issue("robots_meta", "technical", False, "warning",
                             "Page has nofollow directive - links not followed by crawlers",
                             "Consider removing nofollow if you want crawlers to follow links", 5))
    else:
        issues.append(_issue("robots_meta", "technical", True, "pass",
                             "No indexing restrictions found", "", 15))

    # 11. 词数
    body_text = soup.get_text(separator=" ", strip=True)
    word_count = len(body_text.split())
    if word_count < 300:
        issues.append(_issue("content_word_count", "technical", False, "warning",
                             f"Low word count ({word_count} words)",
                             "Add more comprehensive content (aim for 500+ words)", 10))
    elif word_count < 500:
        issues.append(_issue("content_word_count", "technical", False, "notice",
                             f"Moderate word count ({word_count} words)",
                             "Consider expanding to 500+ words for better ranking", 10))
    else:
        issues.append(_issue("content_word_count", "technical", True, "pass",
                             f"Good content length ({word_count} words)", "", 10))

    # 12. 内链数
    domain = urlparse(final_url).netloc
    links = soup.find_all("a", href=True)
    internal_count = sum(1 for link in links if _is_internal_link(link.get("href", ""), domain))
    external_count = len(links) - internal_count
    if internal_count < 3:
        issues.append(_issue("internal_linking", "technical", False, "notice",
                             f"Only {internal_count} internal links",
                             "Add more internal links (5-10) to improve site structure", 5))
    else:
        issues.append(_issue("internal_linking", "technical", True, "pass",
                             f"{internal_count} internal links, {external_count} external", "", 5))

    # 13. html lang
    html_tag = soup.find("html")
    lang_attr = html_tag.get("lang") if html_tag else None
    if not lang_attr:
        issues.append(_issue("language_tag", "technical", False, "notice",
                             "No lang attribute on <html> tag",
                             "Add lang='en' (or appropriate language) to <html> tag", 5))
    else:
        issues.append(_issue("language_tag", "technical", True, "pass",
                             f"Language set to: {lang_attr}", "", 5))

    # 14. sitemap 存在
    if sitemap_found:
        issues.append(_issue("sitemap_xml", "technical", True, "pass",
                             "Sitemap.xml found", "", 5))
    else:
        issues.append(_issue(
            "sitemap_xml",
            "technical",
            False,
            "warning",
            "No sitemap.xml found",
            "Add sitemap.xml to help search engines and AI crawlers discover content",
            5,
        ))

    # 15. 响应时间
    if response_time_ms < 500:
        issues.append(_issue("response_time", "technical", True, "pass",
                             f"Fast response time ({response_time_ms}ms)", "", 5))
    elif response_time_ms < 1000:
        issues.append(_issue("response_time", "technical", False, "notice",
                             f"Moderate response time ({response_time_ms}ms)",
                             "Consider optimizing for sub-500ms response time", 5))
    elif response_time_ms < 2000:
        issues.append(_issue("response_time", "technical", False, "warning",
                             f"Slow response time ({response_time_ms}ms)",
                             "Optimize server response time to under 1 second", 5))
    else:
        issues.append(_issue("response_time", "technical", False, "error",
                             f"Very slow response time ({response_time_ms}ms)",
                             "Critical: response time over 2 seconds significantly impacts SEO",
                             5))

    # 16. hreflang x-default
    hreflang_tags = soup.find_all("link", attrs={"rel": "alternate", "hreflang": True})
    if hreflang_tags:
        langs = [tag.get("hreflang", "") for tag in hreflang_tags]
        has_x_default = "x-default" in langs
        display = langs[:5]
        more_text = f" (+{len(langs) - 5} more)" if len(langs) > 5 else ""
        if has_x_default:
            issues.append(_issue("hreflang_tags", "technical", True, "pass",
                                 f"Hreflang configured for {len(langs)} versions including "
                                 f"x-default: {', '.join(display)}{more_text}", "", 5))
        else:
            issues.append(_issue("hreflang_tags", "technical", False, "notice",
                                 f"Hreflang present ({len(langs)} versions) but missing "
                                 f"x-default: {', '.join(display)}{more_text}",
                                 "Add x-default hreflang to specify the default/fallback page",
                                 5))
    else:
        issues.append(_issue("hreflang_tags", "technical", True, "pass",
                             "No hreflang tags (single-language site)", "", 5))

    return issues


def _extract_schema_data(
    soup: BeautifulSoup,
) -> tuple[list[str], list[dict[str, Any]], dict[str, Any] | None]:
    """提取全部 JSON-LD：@graph 展平、类型清单、首个 Organization 系 schema。"""
    schema_types: list[str] = []
    all_schemas: list[dict[str, Any]] = []
    org_schema: dict[str, Any] | None = None
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = (script.string or "").strip().removeprefix("<!--").removesuffix("-->").strip()
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(data, dict) and "@graph" in data:
            items = data["@graph"]
        elif isinstance(data, list):
            items = data
        else:
            items = [data]
        for item in items:
            if not isinstance(item, dict):
                continue
            all_schemas.append(item)
            schema_type = item.get("@type")
            if isinstance(schema_type, list):
                types: list[str] = [t for t in schema_type if isinstance(t, str)]
            elif isinstance(schema_type, str) and schema_type:
                types = [schema_type]
            else:
                types = []
            schema_types.extend(types)
            if org_schema is None and any(t in ORG_SCHEMA_TYPES for t in types):
                org_schema = item
    return list(dict.fromkeys(schema_types)), all_schemas, org_schema


def _org_completeness(org_schema: dict[str, Any] | None) -> float:
    """Organization 完整度加权（name/url 各 0.2，logo/description 各 0.15，...）。"""
    if not org_schema:
        return 0.0
    score = 0.0
    if org_schema.get("name"):
        score += 0.2
    if org_schema.get("url"):
        score += 0.2
    if org_schema.get("logo"):
        score += 0.15
    if org_schema.get("description"):
        score += 0.15
    if org_schema.get("sameAs"):
        score += 0.1
    if org_schema.get("address"):
        score += 0.1
    if org_schema.get("contactPoint"):
        score += 0.05
    if org_schema.get("foundingDate"):
        score += 0.025
    if org_schema.get("founder") or org_schema.get("founders"):
        score += 0.025
    return min(1.0, score)


def _count_same_as(org_schema: dict[str, Any] | None) -> int:
    if not org_schema:
        return 0
    same_as = org_schema.get("sameAs", [])
    if isinstance(same_as, str):
        return 1
    if isinstance(same_as, list):
        return len(same_as)
    return 0


def _check_freshness(
    soup: BeautifulSoup, all_schemas: list[dict[str, Any]]
) -> dict[str, Any]:
    """内容新鲜度：内容 schema 的 datePublished/dateModified，或 html <time>。"""
    has_published = False
    has_modified = False
    dates_found: list[str] = []
    for schema in all_schemas:
        if schema.get("@type") not in CONTENT_SCHEMA_TYPES + ("WebPage",):
            continue
        if schema.get("datePublished"):
            has_published = True
            dates_found.append("schema:datePublished")
        if schema.get("dateModified"):
            has_modified = True
            dates_found.append("schema:dateModified")
    if soup.find_all("time", attrs={"datetime": True}) and not has_published:
        has_published = True
        dates_found.append("html:time")
    return {
        "has_date_published": has_published,
        "has_date_modified": has_modified,
        "dates_found": dates_found,
    }


def _run_structured_data_checks(soup: BeautifulSoup) -> list[dict[str, Any]]:
    """6 项结构化数据检查。"""
    issues: list[dict[str, Any]] = []
    schema_types, all_schemas, org_schema = _extract_schema_data(soup)

    # 1. Organization 完整度
    completeness = _org_completeness(org_schema)
    if org_schema is None:
        issues.append(_issue("org_schema_completeness", "structured_data", False, "warning",
                             "No Organization schema found",
                             "Add Organization schema with name, url, logo, description, and sameAs links",
                             10))
    elif completeness < 0.5:
        issues.append(_issue("org_schema_completeness", "structured_data", False, "warning",
                             f"Organization schema incomplete ({completeness * 100:.0f}%)",
                             "Add missing fields: logo, description, sameAs links to Wikipedia/LinkedIn",
                             10))
    else:
        issues.append(_issue("org_schema_completeness", "structured_data", True, "pass",
                             f"Organization schema complete ({completeness * 100:.0f}%)", "", 10))

    # 2. FAQ schema
    has_faq = any(t in ("FAQPage", "Question") for t in schema_types)
    if has_faq:
        issues.append(_issue("faq_schema", "structured_data", True, "pass",
                             "FAQ schema present", "", 5))
    else:
        issues.append(_issue("faq_schema", "structured_data", False, "notice",
                             "No FAQ schema found",
                             "Add FAQPage schema to help AI extract Q&A content", 5))

    # 3. 内容 schema（HowTo/Article）
    found_content = [t for t in schema_types if t in CONTENT_SCHEMA_TYPES]
    if found_content:
        issues.append(_issue("content_schema", "structured_data", True, "pass",
                             f"Content schema present: {', '.join(found_content)}", "", 5))
    else:
        issues.append(_issue("content_schema", "structured_data", False, "notice",
                             "No content schema (HowTo/Article) found",
                             "Add Article or HowTo schema for content-rich pages", 5))

    # 4. sameAs 计数
    same_as_count = _count_same_as(org_schema)
    if same_as_count == 0:
        issues.append(_issue("sameas_links", "structured_data", False, "warning",
                             "No sameAs links in Organization schema",
                             "Add sameAs links to LinkedIn, Wikipedia, Twitter, Crunchbase", 5))
    elif same_as_count < 3:
        issues.append(_issue("sameas_links", "structured_data", False, "notice",
                             f"Only {same_as_count} sameAs link(s)",
                             "Add more sameAs links (aim for 3-5) to strengthen entity recognition",
                             5))
    else:
        issues.append(_issue("sameas_links", "structured_data", True, "pass",
                             f"{same_as_count} sameAs links found", "", 5))

    # 5. 内容新鲜度
    freshness = _check_freshness(soup, all_schemas)
    if not freshness["has_date_published"] and not freshness["has_date_modified"]:
        issues.append(_issue("content_freshness", "structured_data", False, "notice",
                             "No content dates found (datePublished/dateModified)",
                             "Add datePublished and dateModified to Article schema", 5))
    elif not freshness["has_date_modified"]:
        issues.append(_issue("content_freshness", "structured_data", False, "notice",
                             f"Has datePublished but no dateModified "
                             f"({', '.join(freshness['dates_found'])})",
                             "Add dateModified to show content is maintained and up-to-date", 5))
    else:
        issues.append(_issue("content_freshness", "structured_data", True, "pass",
                             f"Content dates present ({', '.join(freshness['dates_found'])})",
                             "", 5))

    # 6. 必填字段表校验
    validation_errors: list[dict[str, Any]] = []
    schemas_checked = 0
    for schema in all_schemas:
        schema_type = schema.get("@type", "Unknown")
        if isinstance(schema_type, list):
            schema_type = schema_type[0] if schema_type else "Unknown"
        if schema_type not in SCHEMA_REQUIRED_FIELDS:
            continue
        schemas_checked += 1
        missing = [f for f in SCHEMA_REQUIRED_FIELDS[schema_type] if not schema.get(f)]
        if missing:
            validation_errors.append({"type": schema_type, "missing_fields": missing})

    if schemas_checked == 0:
        issues.append(_issue("jsonld_validation", "structured_data", True, "pass",
                             "No validatable schemas found", "", 5))
    elif validation_errors:
        error_msgs = [
            f"{e['type']} missing: {', '.join(e['missing_fields'])}"
            for e in validation_errors[:3]
        ]
        issues.append(_issue("jsonld_validation", "structured_data", False, "warning",
                             f"Schema validation errors ({len(validation_errors)}): "
                             f"{'; '.join(error_msgs)}",
                             "Add missing required fields to fix Rich Results eligibility", 5))
    else:
        issues.append(_issue("jsonld_validation", "structured_data", True, "pass",
                             f"All {schemas_checked} schemas have required fields", "", 5))

    return issues


def _find_link_patterns(soup: BeautifulSoup, patterns: list[str]) -> bool:
    """任意 <a href> 命中任一正则即视为存在。"""
    for link in soup.find_all("a", href=True):
        href = link.get("href", "").lower()
        for pattern in patterns:
            if re.search(pattern, href):
                return True
    return False


def _extract_social_links(
    soup: BeautifulSoup, same_as_urls: list[str] | None = None
) -> set[str]:
    """页面链接 + Organization sameAs 中识别社媒平台。"""
    found: set[str] = set()
    for link in soup.find_all("a", href=True):
        href = link.get("href", "").lower()
        for platform, pattern in SOCIAL_PATTERNS.items():
            if re.search(pattern, href):
                found.add(platform)
    for url in same_as_urls or []:
        if not isinstance(url, str):
            continue
        lowered = url.lower()
        for platform, pattern in SOCIAL_PATTERNS.items():
            if re.search(pattern, lowered):
                found.add(platform)
    return found


def _has_contact_info(soup: BeautifulSoup) -> dict[str, bool]:
    """正文中检索邮箱/电话/地址。"""
    text = soup.get_text(separator=" ", strip=True)
    return {
        "has_email": bool(EMAIL_RE.search(text)),
        "has_phone": any(p.search(text) for p in PHONE_RES),
        "has_address": any(p.search(text) for p in ADDRESS_RES),
    }


def _run_authority_checks(
    soup: BeautifulSoup, same_as_urls: list[str] | None = None
) -> list[dict[str, Any]]:
    """3 项权威信号检查（about / 联系方式 / 社媒链接）。"""
    issues: list[dict[str, Any]] = []

    has_about = _find_link_patterns(soup, ABOUT_PATTERNS)
    issues.append(_issue("about_page", "authority", has_about, "pass" if has_about else "notice",
                         "About page link found" if has_about else "No About page link found",
                         "" if has_about else "Add a visible link to your About/Company page for trust signals",
                         5))

    contact_info = _has_contact_info(soup)
    has_any_contact = contact_info["has_email"] or contact_info["has_phone"] or contact_info["has_address"]
    has_contact_page = _find_link_patterns(soup, CONTACT_PATTERNS)
    if not has_any_contact and not has_contact_page:
        issues.append(_issue("contact_info", "authority", False, "warning",
                             "No contact information found",
                             "Add visible email, phone, or address for trust and local SEO", 5))
    else:
        contact_types = []
        if contact_info["has_email"]:
            contact_types.append("email")
        if contact_info["has_phone"]:
            contact_types.append("phone")
        if contact_info["has_address"]:
            contact_types.append("address")
        if has_contact_page:
            contact_types.append("contact page")
        issues.append(_issue("contact_info", "authority", True, "pass",
                             f"Contact info found: {', '.join(contact_types)}", "", 5))

    social_links = _extract_social_links(soup, same_as_urls=same_as_urls)
    key_socials = {"linkedin", "twitter"}
    has_key_socials = len(social_links.intersection(key_socials)) > 0
    if len(social_links) == 0:
        issues.append(_issue("social_proof_links", "authority", False, "warning",
                             "No social media links found",
                             "Add links to LinkedIn, Twitter/X for social proof and entity recognition",
                             4))
    elif not has_key_socials:
        issues.append(_issue("social_proof_links", "authority", False, "notice",
                             f"Found social links ({', '.join(social_links)}) but missing "
                             "LinkedIn/Twitter",
                             "Add LinkedIn and Twitter for stronger business authority signals", 4))
    else:
        issues.append(_issue("social_proof_links", "authority", True, "pass",
                             f"Social proof links found: {', '.join(sorted(social_links))}",
                             "", 4))

    return issues


def _evaluate_tier0_critical(issues: list[dict[str, Any]]) -> tuple[bool, int, str]:
    """Tier0：AI 爬虫全封 -> 10；3/4 封 -> 25；noindex -> 5。"""
    blocked = [i["check"] for i in issues if i["check"] in CRAWLER_NAMES and not i["passed"]]
    if len(blocked) >= 4:
        return False, 10, "Blocks all AI crawlers - invisible to AI"
    if len(blocked) >= 3:
        return False, 25, f"Blocks most AI crawlers ({len(blocked)}/4)"
    for issue in issues:
        if (
            issue["check"] == "robots_meta"
            and not issue["passed"]
            and "noindex" in issue["message"].lower()
        ):
            return False, 5, "Has noindex - won't be indexed by AI"
    return True, 100, "AI can access site"


def _evaluate_tier1_essential(issues: list[dict[str, Any]]) -> tuple[bool, int, str]:
    """Tier1：缺 Organization schema -> 45；缺 title/HTTPS -> 55。"""
    has_org = False
    has_title = False
    has_https = False
    for issue in issues:
        check = issue["check"]
        message = issue["message"].lower()
        if check == "org_schema_completeness" and "no organization schema" not in message:
            has_org = True
        elif check == "title_tag" and "missing title" not in message:
            has_title = True
        elif check == "https" and issue["passed"]:
            has_https = True
    missing = []
    if not has_org:
        missing.append("Organization schema")
    if not has_title:
        missing.append("title tag")
    if not has_https:
        missing.append("HTTPS")
    if not has_org:
        return False, 45, "Missing Organization schema - AI can't identify entity"
    if missing:
        return False, 55, f"Missing essentials: {', '.join(missing)}"
    return True, 100, "Has essential elements"


def _evaluate_tier2_important(issues: list[dict[str, Any]]) -> tuple[bool, int, str]:
    """Tier2：schema 质量/内容深度 -> 75 / 85 / 90 / 95。"""
    org_partial = False
    org_complete = False
    has_meta_desc = False
    good_content = False
    has_sameas = False
    for issue in issues:
        check = issue["check"]
        message = issue["message"]
        if check == "org_schema_completeness":
            if "no organization schema" not in message.lower():
                org_partial = True
                match = re.search(r"(\d+)%", message)
                if match and int(match.group(1)) >= 70:
                    org_complete = True
        elif check == "meta_description" and "missing" not in message.lower():
            has_meta_desc = True
        elif check == "content_word_count" and issue["passed"]:
            good_content = True
        elif check == "sameas_links" and issue["passed"]:
            has_sameas = True
    important_issues: list[str] = []
    minor_issues: list[str] = []
    if org_partial and not org_complete:
        important_issues.append("incomplete Organization schema")
    if not has_sameas:
        important_issues.append("no sameAs links")
    if not has_meta_desc:
        minor_issues.append("no meta description")
    if not good_content:
        minor_issues.append("thin content")
    if len(important_issues) >= 2:
        return False, 75, f"Issues: {', '.join(important_issues)}"
    if len(important_issues) == 1:
        return False, 85, f"Issue: {important_issues[0]}"
    if len(minor_issues) >= 2:
        return False, 90, f"Minor issues: {', '.join(minor_issues)}"
    if len(minor_issues) == 1:
        return False, 95, f"Minor: {minor_issues[0]}"
    return True, 100, "Excellent AEO optimization"


def _calculate_base_score(issues: list[dict[str, Any]]) -> float:
    """基础分 = Σ(severity 值 × impact) / Σimpact。"""
    total = 0
    earned = 0.0
    for issue in issues:
        impact = issue.get("score_impact", 5)
        total += impact
        if issue["passed"]:
            earned += impact
        else:
            earned += impact * SEVERITY_VALUE.get(issue["severity"], 0.0)
    if total > 0:
        return (earned / total) * 100
    return 0.0


def _calculate_tiered_score(
    issues: list[dict[str, Any]],
) -> tuple[float, dict[str, Any]]:
    """分层封顶：最终 = min(tier0 cap, tier1 cap, tier2 cap, 基础分)。"""
    tier0_ok, tier0_cap, tier0_reason = _evaluate_tier0_critical(issues)
    tier1_ok, tier1_cap, tier1_reason = _evaluate_tier1_essential(issues)
    tier2_ok, tier2_cap, tier2_reason = _evaluate_tier2_important(issues)
    base = _calculate_base_score(issues)
    final = round(min(tier0_cap, tier1_cap, tier2_cap, base), 1)
    limiting_tier = "base"
    limiting_reason = "Check performance"
    if tier0_cap <= final + 1:
        limiting_tier, limiting_reason = "tier0", tier0_reason
    elif tier1_cap <= final + 1:
        limiting_tier, limiting_reason = "tier1", tier1_reason
    elif tier2_cap <= final + 1:
        limiting_tier, limiting_reason = "tier2", tier2_reason
    tier_details = {
        "tier0": {"passed": tier0_ok, "cap": tier0_cap, "reason": tier0_reason},
        "tier1": {"passed": tier1_ok, "cap": tier1_cap, "reason": tier1_reason},
        "tier2": {"passed": tier2_ok, "cap": tier2_cap, "reason": tier2_reason},
        "base_score": round(base, 1),
        "limiting_tier": limiting_tier,
        "limiting_reason": limiting_reason,
    }
    return final, tier_details


def _calculate_grade(score: float) -> str:
    """等级：A+ >=90 / A >=80 / B >=65 / C >=45 / D >=25 / F。"""
    if score >= 90:
        return "A+"
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 45:
        return "C"
    if score >= 25:
        return "D"
    return "F"


async def _fetch_optional(fetcher: HttpFetcher, url: str) -> str | None:
    """可选抓取（robots.txt / sitemap.xml）；失败返回 None。"""
    try:
        return await fetcher.request_text("GET", url)
    except ProviderError:
        return None


def _source_url_for(check: str, url: str) -> str:
    """证据来源 URL：爬虫检查 -> robots.txt，sitemap 检查 -> sitemap.xml。"""
    if check in CRAWLER_NAMES:
        return robots_key(url)
    if check == "sitemap_xml":
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}/sitemap.xml"
    return url


def _content_hash_for(
    check: str, *, page_hash: str, robots_hash: str, sitemap_hash: str
) -> str:
    """按来源选择 content_hash。"""
    if check in CRAWLER_NAMES:
        return robots_hash
    if check == "sitemap_xml":
        return sitemap_hash
    return page_hash


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _head(text: str, limit: int = 240) -> str:
    return _squash(text[:limit])


def _excerpt_around(text: str, needle: str, radius: int = 140) -> str:
    """从响应文本截取触发片段（命中词附近窗口，未命中则取头部）。"""
    if not text:
        return ""
    idx = text.lower().find(needle.lower()) if needle else -1
    if idx < 0:
        return _head(text, radius * 2)
    start = max(0, idx - radius)
    end = min(len(text), idx + max(len(needle), 1) + radius)
    return _squash(text[start:end])


def _first_jsonld(soup: BeautifulSoup) -> str:
    """第一个 JSON-LD 脚本原文（用于证据摘录）。"""
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        if script.string:
            return script.string.strip()
    return ""


STRUCTURED_CHECK_NAMES = frozenset({
    "structured_data_presence",
    "org_schema_completeness",
    "faq_schema",
    "content_schema",
    "sameas_links",
    "content_freshness",
    "jsonld_validation",
})

CRAWLER_EXCERPT_NEEDLES: dict[str, str] = {
    "gptbot_access": "gptbot",
    "claude_access": "claude",
    "perplexitybot_access": "perplexitybot",
    "ccbot_access": "ccbot",
}


def _excerpt_for(check: str, page: _PageSnapshot) -> str:
    """按检查名选择证据 raw_excerpt 来源与触发片段。"""
    if check in CRAWLER_EXCERPT_NEEDLES:
        needle = CRAWLER_EXCERPT_NEEDLES[check]
        return _excerpt_around(page.robots_txt, needle, radius=120) or _head(page.robots_txt)
    if check == "sitemap_xml":
        return _head(page.sitemap_txt)
    if check in STRUCTURED_CHECK_NAMES:
        return _head(_first_jsonld(page.soup), 400)
    if check == "content_word_count":
        return _head(page.text, 240)
    if check == "about_page":
        return _excerpt_around(page.text, "/about", radius=80)
    if check == "contact_info":
        return _excerpt_around(page.text, "@", radius=100)
    if check == "social_proof_links":
        excerpt = _excerpt_around(page.html, "linkedin", radius=120)
        return excerpt or _excerpt_around(page.html, "twitter", radius=120)
    needles = {
        "title_tag": "<title",
        "meta_description": 'name="description"',
        "h1_tag": "<h1",
        "heading_structure": "<h2",
        "image_alt_text": "<img",
        "mobile_viewport": "viewport",
        "https": "<html",
        "canonical_tag": "canonical",
        "robots_meta": "robots",
        "internal_linking": "<a ",
        "language_tag": "<html",
        "hreflang_tags": "hreflang",
        "response_time": "<html",
    }
    return _excerpt_around(page.html, needles.get(check, ""))


def _fetch_failure(url: str, message: str, *, code: str = "fetch_failed") -> dict[str, Any]:
    """抓取失败：score=0 / F，全部检查计为 fail。"""
    now = datetime.now(UTC)
    issue = _issue("fetch", "critical", False, "error", message,
                   "确保 URL 可访问且未被 robots.txt 禁止", 0)
    issue["code"] = code
    return {
        "url": url,
        "score": 0.0,
        "max_score": MAX_SCORE,
        "grade": "F",
        "checks_passed": 0,
        "checks_failed": TOTAL_CHECKS,
        "issues": [issue],
        "tier_details": {
            "tier0": {"passed": False, "cap": 0, "reason": message},
            "tier1": {"passed": False, "cap": 0, "reason": message},
            "tier2": {"passed": False, "cap": 0, "reason": message},
            "base_score": 0.0,
            "limiting_tier": "tier0",
            "limiting_reason": message,
        },
        "fetch_time_ms": 0,
        "evidence": [
            {
                "check": "fetch",
                "severity": "error",
                "source_url": url,
                "fetched_at": now,
                "content_hash": "",
                "raw_excerpt": message,
            }
        ],
    }


async def run_health_check(url: str, settings: Any) -> dict[str, Any]:
    """运行 29 项 AEO 健康检查并返回分层封顶评分。

    返回 dict：url / score / max_score / grade / checks_passed / checks_failed /
    issues（未通过项）/ tier_details / fetch_time_ms / evidence（每项含来源 URL、
    fetched_at UTC、content_hash sha256 与触发片段 raw_excerpt）。
    """
    if not url.startswith("http"):
        url = f"https://{url}"
    fetcher = HttpFetcher(
        "website_health",
        cache_dir=settings.data_dir / "cache" / "website_health",
        cache_ttl=settings.http_cache_ttl_seconds,
        min_interval=settings.http_min_interval_seconds,
        robots_policy=settings.robots_unknown_policy,
    )
    try:
        allowed = await check_robots_allowed(
            url, fetcher, unknown_policy=settings.robots_unknown_policy
        )
        if not allowed:
            return _fetch_failure(url, f"robots.txt 不允许抓取: {url}", code="robots_blocked")
        started = time.perf_counter()
        html = await fetcher.request_text("GET", url)
        fetch_time_ms = int((time.perf_counter() - started) * 1000)
        robots_txt = await _fetch_optional(fetcher, robots_key(url))
        parsed = urlparse(url)
        sitemap_url = f"{parsed.scheme}://{parsed.netloc}/sitemap.xml"
        sitemap_txt = await _fetch_optional(fetcher, sitemap_url)
    except ProviderError as exc:
        return _fetch_failure(url, f"无法抓取页面: {exc}", code=exc.code)
    finally:
        await fetcher.aclose()

    fetched_at = datetime.now(UTC)
    page_hash = hashlib.sha256(html.encode("utf-8")).hexdigest()
    robots_hash = hashlib.sha256((robots_txt or "").encode("utf-8")).hexdigest()
    sitemap_hash = hashlib.sha256((sitemap_txt or "").encode("utf-8")).hexdigest()

    soup = BeautifulSoup(html, "html.parser")
    page = _PageSnapshot(
        html=html,
        robots_txt=robots_txt or "",
        sitemap_txt=sitemap_txt or "",
        soup=soup,
        text=soup.get_text(separator=" ", strip=True),
        url=url,
    )

    crawler = _run_crawler_checks(page.robots_txt)
    technical = _run_technical_checks(
        soup, url, sitemap_found=sitemap_txt is not None, response_time_ms=fetch_time_ms
    )
    structured = _run_structured_data_checks(soup)
    _, _, org_schema = _extract_schema_data(soup)
    same_as_urls: list[str] = []
    if org_schema:
        same_as = org_schema.get("sameAs", [])
        if isinstance(same_as, str):
            same_as_urls = [same_as]
        elif isinstance(same_as, list):
            same_as_urls = [u for u in same_as if isinstance(u, str)]
    authority = _run_authority_checks(soup, same_as_urls)

    all_results = technical + structured + crawler + authority
    score, tier_details = _calculate_tiered_score(all_results)
    passed = sum(1 for r in all_results if r["passed"])
    evidence = [
        {
            "check": r["check"],
            "severity": r["severity"],
            "source_url": _source_url_for(r["check"], url),
            "fetched_at": fetched_at,
            "content_hash": _content_hash_for(
                r["check"], page_hash=page_hash, robots_hash=robots_hash, sitemap_hash=sitemap_hash
            ),
            "raw_excerpt": _excerpt_for(r["check"], page),
        }
        for r in all_results
    ]
    return {
        "url": url,
        "score": score,
        "max_score": MAX_SCORE,
        "grade": _calculate_grade(score),
        "checks_passed": passed,
        "checks_failed": len(all_results) - passed,
        "issues": [r for r in all_results if not r["passed"]],
        "tier_details": tier_details,
        "fetch_time_ms": fetch_time_ms,
        "evidence": evidence,
    }
