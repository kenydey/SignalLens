"""中文财经/行业媒体 allowlist（Tier-1）：逐条人工审核后才启用。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import feedparser

from signallens.providers.base import (
    Provider,
    ProviderError,
    ProviderWarning,
    RunContext,
    SearchHit,
)
from signallens.providers.http_client import HttpFetcher


class ChinaMediaProvider(Provider):
    name = "china_media"
    tier = "tier1"
    terms_status = "unreviewed"

    ALLOWLIST_FILE = Path(__file__).resolve().parents[3] / "data" / "media_allowlist.json"

    def load_entries(self) -> list[dict[str, str]]:
        if not self.ALLOWLIST_FILE.exists():
            return []
        return json.loads(self.ALLOWLIST_FILE.read_text(encoding="utf-8")).get("entries", [])

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        entries = [e for e in self.load_entries() if e.get("terms_status") == "approved"]
        if not entries:
            raise ProviderWarning(self.name, "allowlist 为空或没有已审核条目")
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
            min_interval=settings.http_min_interval_seconds,
            robots_policy=settings.robots_unknown_policy,
        )
        hits: list[SearchHit] = []
        try:
            for entry in entries:
                if entry.get("kind") != "rss":
                    ctx.warn(self.name, f"跳过非 RSS 条目（待逐站接入）: {entry.get('name')}")
                    continue
                try:
                    text = await fetcher.request_text("GET", entry["url"])
                except ProviderError as exc:
                    ctx.warn(self.name, f"条目失败跳过: {entry.get('name')} {exc}")
                    continue
                feed = feedparser.parse(text)
                for item in feed.entries[:settings.search_max_results_per_query]:
                    hits.append(
                        SearchHit(
                            provider=self.name, query=query, rank=len(hits) + 1,
                            title=item.get("title", ""), url=item.get("link", ""),
                            snippet=item.get("summary", ""), locale="zh-CN",
                            raw={"entry": entry.get("name", "")},
                        )
                    )
            return hits
        finally:
            await fetcher.aclose()
