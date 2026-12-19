"""信号检测：关键词规则 + 招聘帖双路解析（hiring + technology 共享证据）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from signallens.providers.base import FetchedDocument


@dataclass
class SignalDraft:
    signal_type: str
    company_name: str
    company_domain: str | None
    evidence_id: int | None
    quote: str = ""
    attributes: dict[str, Any] = field(default_factory=dict)
    published_at: datetime | None = None
    strength: str = "medium"


EXPANSION_PATTERNS = [
    "新建", "扩建", "扩产", "新工厂", "生产基地", "产能", "投资建设",
    "new plant", "new factory", "expansion", "expand production",
]
FUNDING_PATTERNS = [
    "融资", "募资", "投资轮", "A轮", "B轮", "C轮", "战略投资", "IPO", "上市",
    "funding", "series a", "series b", "raised", "ipo",
]
PROCUREMENT_PATTERNS = ["招标", "中标", "采购公告", "tender", "awarded", "procurement"]
CONTRACT_PATTERNS = ["重大合同", "签署合同", "合同金额", "contract", "signed agreement"]
PRODUCT_PATTERNS = ["发布", "新品", "上线", "launch", "release", "announces"]

TYPE_PATTERNS: dict[str, list[str]] = {
    "expansion": EXPANSION_PATTERNS,
    "funding": FUNDING_PATTERNS,
    "procurement": PROCUREMENT_PATTERNS,
    "contract_award": CONTRACT_PATTERNS,
    "product_launch": PRODUCT_PATTERNS,
}


def _find_quote(text: str, patterns: list[str]) -> str:
    for pattern in patterns:
        idx = text.lower().find(pattern.lower())
        if idx >= 0:
            start = max(0, idx - 40)
            return text[start:idx + 80].strip()
    return ""


class JobSignalExtractor:
    """同一条 JD Evidence 产出 hiring 与 technology 两个 Signal（各自独立信号）。"""

    def extract(self, doc: FetchedDocument) -> list[SignalDraft]:
        title = doc.title or ""
        text = " ".join(part for part in (title, doc.raw_excerpt) if part)
        drafts: list[SignalDraft] = []
        if any(word in text for word in ("工程师", "经理", "招聘", "职位", "jobs", "engineer", "hiring")):
            drafts.append(
                SignalDraft(
                    signal_type="hiring",
                    company_name=doc.author_publisher or title,
                    company_domain=doc.metadata.get("domain"),
                    evidence_id=doc.metadata.get("evidence_id"),
                    quote=_find_quote(text, ["招聘", "工程师", "jobs", "engineer", "职位"]),
                    attributes={"title": title, "source": doc.source_url},
                    published_at=doc.published_at or doc.fetched_at,
                    strength="medium",
                )
            )
        technologies = doc.metadata.get("technologies") or []
        if technologies:
            drafts.append(
                SignalDraft(
                    signal_type="technology",
                    company_name=doc.author_publisher or title,
                    company_domain=doc.metadata.get("domain"),
                    evidence_id=doc.metadata.get("evidence_id"),
                    quote=title,
                    attributes={"technologies": technologies, "source": doc.source_url},
                    published_at=doc.published_at or doc.fetched_at,
                    strength="low",
                )
            )
        return drafts


def detect_keyword_signals(doc: FetchedDocument, enabled_types: list[str]) -> list[SignalDraft]:
    """按关键词规则从文档摘录检测信号；只处理启用类型。"""
    title = doc.title or ""
    text = " ".join(part for part in (title, doc.raw_excerpt) if part)
    drafts: list[SignalDraft] = []
    for signal_type, patterns in TYPE_PATTERNS.items():
        if signal_type not in enabled_types:
            continue
        if any(pattern.lower() in text.lower() for pattern in patterns):
            drafts.append(
                SignalDraft(
                    signal_type=signal_type,
                    company_name=doc.author_publisher or doc.title or "",
                    company_domain=doc.metadata.get("domain"),
                    evidence_id=doc.metadata.get("evidence_id"),
                    quote=_find_quote(text, patterns),
                    attributes={"source": doc.source_url},
                    published_at=doc.published_at or doc.fetched_at,
                    strength="medium",
                )
            )
    return drafts


def now_utc() -> datetime:
    return datetime.now(UTC)
