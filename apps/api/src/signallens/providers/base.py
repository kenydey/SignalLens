"""Provider 协议与数据结构。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass
class SearchHit:
    provider: str
    query: str
    rank: int
    title: str
    url: str
    snippet: str = ""
    locale: str = ""
    published_at: datetime | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class FetchedDocument:
    provider: str
    source_url: str
    canonical_url: str
    title: str
    published_at: datetime | None
    raw_excerpt: str
    author_publisher: str = ""
    signal_hints: list[str] = field(default_factory=list)
    fetched_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    content_hash: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class ProviderError(Exception):
    """provider 层错误；retryable 只对暂时性错误为 True。"""

    def __init__(self, provider: str, message: str, *, retryable: bool = False, code: str = "provider_error"):
        super().__init__(f"[{provider}] {message}")
        self.provider = provider
        self.retryable = retryable
        self.code = code


class ProviderWarning(Exception):
    """Tier-1 降级原因；由 run 记录为 provider_warning，不使 run 失败。"""

    def __init__(self, provider: str, reason: str):
        super().__init__(f"[{provider}] {reason}")
        self.provider = provider
        self.reason = reason


@dataclass
class RunContext:
    """一次 run 的 provider 调用上下文。"""

    mode: str = "live"
    warnings: list[dict[str, str]] = field(default_factory=list)

    def warn(self, provider: str, reason: str) -> None:
        self.warnings.append({"provider": provider, "reason": reason})


class Provider(ABC):
    """统一 provider 协议：搜索 / 抓取共用，能力按需实现。"""

    name: str = "abstract"
    tier: str = "tier1"  # tier0 | tier1 | optional
    requires_key: bool = False
    terms_status: str = "unreviewed"  # unreviewed | approved | denied
    terms_url: str = ""

    def available(self, settings: Any) -> bool:
        """是否可启用（key / 条款 / 平台能力）。"""
        if self.requires_key:
            return False
        return self.terms_status != "denied"

    @abstractmethod
    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        """搜索候选线索；仅用于发现，不直接成为 Evidence。"""

    async def fetch_document(self, url: str, ctx: RunContext, settings: Any) -> FetchedDocument:
        """抓取原始页面生成候选文档（默认不支持）。"""
        raise ProviderError(self.name, "fetch 未实现", code="not_implemented")
