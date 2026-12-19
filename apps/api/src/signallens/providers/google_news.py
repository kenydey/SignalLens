"""Google News RSS（Tier-0）：公开 RSS 只作为发现线索。"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import feedparser

from signallens.providers.base import Provider, RunContext, SearchHit
from signallens.providers.http_client import HttpFetcher


class GoogleNewsProvider(Provider):
    name = "google_news"
    tier = "tier0"
    terms_status = "approved"
    terms_url = "https://news.google.com/rss"

    RSS_URL = "https://news.google.com/rss/search"

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
                        min_interval=settings.http_min_interval_seconds,
            robots_policy=settings.robots_unknown_policy,
        )
        try:
            params = {"q": query, "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-Hans"}
            text = await fetcher.request_text("GET", self.RSS_URL, params=params)
        finally:
            await fetcher.aclose()
        feed = feedparser.parse(text)
        hits: list[SearchHit] = []
        for rank, entry in enumerate(feed.entries, start=1):
            published = None
            for key in ("published_parsed", "updated_parsed"):
                parsed = entry.get(key)
                if parsed:
                    from time import mktime

                    published = datetime.fromtimestamp(mktime(parsed), tz=UTC)
                    break
            hits.append(
                SearchHit(
                    provider=self.name,
                    query=query,
                    rank=rank,
                    title=entry.get("title", ""),
                    url=entry.get("link", ""),
                    snippet=entry.get("summary", ""),
                    locale="zh-CN",
                    published_at=published,
                )
            )
        return hits