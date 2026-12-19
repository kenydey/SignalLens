"""公开 ATS 职位板（Tier-0）：只取雇主主动公开的 board，不猜 token。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from signallens.providers.base import Provider, RunContext, SearchHit
from signallens.providers.http_client import HttpFetcher


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


class PublicAtsProvider(Provider):
    """Greenhouse / Lever / Ashby 公开职位端点；token 由候选公司已知 board 提供。"""

    name = "public_ats"
    tier = "tier0"
    terms_status = "approved"

    def __init__(self, token: str, kind: str = "greenhouse"):
        if kind not in ("greenhouse", "lever", "ashby"):
            raise ValueError(f"不支持的 ATS: {kind}")
        if not token:
            raise ValueError("公开 board token 不能为空；不允许猜测")
        self.token = token
        self.kind = kind

    def _url(self) -> str:
        if self.kind == "greenhouse":
            return f"https://boards-api.greenhouse.io/v1/boards/{self.token}/jobs"
        if self.kind == "lever":
            return f"https://api.lever.co/v0/postings/{self.token}?mode=json"
        return f"https://api.ashbyhq.com/posting-api/job-board/{self.token}"

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
                        min_interval=settings.http_min_interval_seconds,
        )
        try:
            payload = await fetcher.request_json("GET", self._url())
        finally:
            await fetcher.aclose()
        if self.kind == "greenhouse":
            jobs = payload.get("jobs", [])
            hits: list[SearchHit] = []
            for rank, job in enumerate(jobs, start=1):
                hits.append(
                    SearchHit(
                        provider=self.name,
                        query=query,
                        rank=rank,
                        title=job.get("title", ""),
                        url=job.get("absolute_url") or "",
                        snippet=str(job.get("location") or {}),
                        published_at=_parse_iso(job.get("updated_at")),
                        raw=job,
                    )
                )
            return hits
        if self.kind == "lever":
            rows = payload if isinstance(payload, list) else []
            return [
                SearchHit(
                    provider=self.name, query=query, rank=i + 1,
                    title=row.get("text", ""),
                    url=row.get("hostedUrl", ""),
                    snippet=str(row.get("categories") or {}),
                    published_at=_parse_iso(row.get("createdAt")),
                    raw=row,
                )
                for i, row in enumerate(rows)
            ]
        jobs = payload.get("jobs", [])
        return [
            SearchHit(
                provider=self.name, query=query, rank=i + 1,
                title=job.get("title", ""),
                url=job.get("jobUrl") or "",
                snippet=str(job.get("location") or ""),
                published_at=_parse_iso(job.get("publishedAt")),
                raw=job,
            )
            for i, job in enumerate(jobs)
        ]