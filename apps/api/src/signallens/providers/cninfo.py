"""巨潮资讯 CNINFO 公告（Tier-0）：上市公司公告检索。"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from signallens.providers.base import Provider, RunContext, SearchHit
from signallens.providers.http_client import HttpFetcher


class CninfoProvider(Provider):
    name = "cninfo"
    tier = "tier0"
    terms_status = "approved"
    terms_url = "http://www.cninfo.com.cn/"

    QUERY_URL = "http://www.cninfo.com.cn/new/hisAnnouncement/query"

    @staticmethod
    def _published(millis: int) -> datetime | None:
        if not millis:
            return None
        return datetime.fromtimestamp(int(millis) / 1000, tz=UTC)

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
                        min_interval=settings.http_min_interval_seconds,
        )
        body = {
            "pageNum": "1",
            "pageSize": "30",
            "column": "szse",
            "tabName": "fulltext",
            "plate": "",
            "stock": "",
            "searchkey": query,
            "secid": "",
            "category": "",
            "trade": "",
            "seDate": "",
        }
        try:
            payload = await fetcher.request_json("POST", self.QUERY_URL, json_body=body)
        finally:
            await fetcher.aclose()
        rows = payload.get("announcements") or []
        hits: list[SearchHit] = []
        for rank, row in enumerate(rows, start=1):
            adjunct = row.get("adjunctUrl") or ""
            hits.append(
                SearchHit(
                    provider=self.name,
                    query=query,
                    rank=rank,
                    title=row.get("announcementTitle", ""),
                    url=f"http://static.cninfo.com.cn/{adjunct}" if adjunct else row.get("announcementUrl", ""),
                    snippet=f"{row.get('secName', '')} {row.get('announcementTypeName', '')}",
                    locale="zh-CN",
                    published_at=self._published(row.get("announcementTime", 0)),
                    raw=row,
                )
            )
        return hits