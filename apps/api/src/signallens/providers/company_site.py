"""公司公开主页技术栈检测（Tier-0）：单次快照，不做“变化”判定。"""
from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from typing import Any

from signallens.providers.base import FetchedDocument, Provider, ProviderError, RunContext
from signallens.providers.http_client import HttpFetcher
from signallens.providers.robots import check_robots_allowed

# 指纹合并自 SignalLens 自有 + intent-engine(MIT, Copyright 2026 Abdul Wasay) signals.py TECH_FOOTPRINTS
TECH_FINGERPRINTS: dict[str, list[str]] = {
    "wordpress": ["wp-content", "wp-includes"],
    "shopify": ["cdn.shopify.com", "shopify.theme", "myshopify.com", "shopify.shop"],
    "react": ["react.production", "react-dom", "_reactroot", "data-reactroot"],
    "vue": ["vue.js", "__vue__"],
    "next.js": ["/_next/", "__next_data__"],
    "angular": ["ng-version"],
    "jquery": ["jquery.min.js"],
    "salesforce": ["salesforce.com", "force.com", "salesforce-live-agent", "pardot"],
    "hubspot": ["js.hs-scripts.com", "hubspot.com", "hs-analytics", "hsforms.net"],
    "stripe": ["js.stripe.com", "stripe.com/v3", "checkout.stripe.com"],
    "google-analytics": ["google-analytics.com", "googletagmanager.com", "gtag("],
    "intercom": ["widget.intercom.io", "intercomcdn.com"],
    "segment": ["cdn.segment.com", "analytics.js"],
    "mailchimp": ["chimpstatic.com", "mailchimp.com"],
    "zendesk": ["static.zdassets.com", "zendesk.com/embeddable"],
    "hotjar": ["static.hotjar.com", "hotjar.com"],
}

TITLE_RE = re.compile(r"<title[^>]*>([\s\S]*?)</title>", re.IGNORECASE)


class CompanySiteProvider(Provider):
    name = "company_site"
    tier = "tier0"
    terms_status = "approved"

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list:
        raise ProviderError(self.name, "公司官网 provider 不提供关键词搜索", code="not_implemented")

    async def fetch_document(self, url: str, ctx: RunContext, settings: Any) -> FetchedDocument:
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
                        min_interval=settings.http_min_interval_seconds,
            robots_policy=settings.robots_unknown_policy,
        )
        try:
            allowed = await check_robots_allowed(url, fetcher, unknown_policy=settings.robots_unknown_policy)
            if not allowed:
                raise ProviderError(self.name, f"robots 不允许抓取: {url}", code="robots_blocked")
            text = await fetcher.request_text("GET", url)
        finally:
            await fetcher.aclose()
        title_match = TITLE_RE.search(text)
        title = title_match.group(1).strip() if title_match else url
        lowered = text.lower()
        detected = [name for name, patterns in TECH_FINGERPRINTS.items() if any(p in lowered for p in patterns)]
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        excerpt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))[:2000]
        return FetchedDocument(
            provider=self.name,
            source_url=url,
            canonical_url=url,
            title=title,
            published_at=None,
            raw_excerpt=excerpt,
            author_publisher=title,
            signal_hints=["technology"],
            fetched_at=datetime.now(UTC),
            content_hash=digest,
            metadata={"technologies": detected},
        )