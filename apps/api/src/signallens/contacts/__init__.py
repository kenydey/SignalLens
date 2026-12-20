"""联系人抽取：只取页面中实际出现的公开业务联系方式，禁止猜测。"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import phonenumbers

from signallens.providers.base import FetchedDocument

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# 通用/非个人业务邮箱本地部分（源自 intent-engine GENERIC_LOCAL_PARTS，MIT）：降噪开关，默认关闭
GENERIC_LOCAL_PARTS = {
    "info", "contact", "sales", "support", "office", "noreply", "no-reply",
    "hello", "admin", "team", "marketing", "press", "careers", "jobs", "hr",
}
PHONE_RE = re.compile(r"(?<![0-9A-Za-z])(?:\+?\d{1,4}[\s-]?)?\(?\d{2,4}\)?[\s-]?\d{3,4}[\s-]?\d{4,6}(?![0-9A-Za-z])")
TITLE_PATTERNS = ["采购", "供应链", "生产", "运营", "总经理", "副总裁", "总监", "负责人", "procurement", "supply chain", "director", "vp"]


@dataclass
class ContactDraft:
    name: str
    title: str | None
    company_id: int
    evidence_id: int
    source_url: str
    fetched_at: datetime
    points: list[dict[str, str]] = field(default_factory=list)


@dataclass
class ContactPointDraft:
    kind: str  # email | phone
    value: str
    normalized: str
    scope: str = "contact"
    source_url: str = "",
    fetched_at: datetime | None = None
    evidence_id: int = 0


def normalize_phone(value: str, region: str = "CN") -> str | None:
    """E.164 规范化（pass1）+ 重解析往返一致校验（pass2，源自 intent-engine 双通道思路，MIT）。

    失败返回 None（不猜测）。
    """
    try:
        parsed = phonenumbers.parse(value, region)
        if not phonenumbers.is_valid_number(parsed):
            return None
        e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        # pass2：E.164 重解析后必须 is_possible + is_valid + 往返一致
        reparsed = phonenumbers.parse(e164, None)
        if not phonenumbers.is_possible_number(reparsed) or not phonenumbers.is_valid_number(reparsed):
            return None
        if phonenumbers.format_number(reparsed, phonenumbers.PhoneNumberFormat.E164) != e164:
            return None
        return e164
    except phonenumbers.NumberParseException:
        return None


def suppression_key(kind: str, value: str) -> str:
    """domain/email/phone 的哈希化 suppression 键。"""
    normalized = normalize_phone(value) if kind == "phone" else value.strip().lower()
    return hashlib.sha256(f"{kind}:{normalized}".encode()).hexdigest()


def is_stale(last_verified_at: datetime | None, now: datetime | None = None, days: int = 90) -> bool:
    if last_verified_at is None:
        return False
    now = now or datetime.now(UTC)
    return (now - last_verified_at) > timedelta(days=days)


def extract_contact_points(doc: FetchedDocument, *, exclude_generic: bool = False) -> list[ContactPointDraft]:
    """从页面文本提取实际出现的邮箱/电话；每个点绑定该文档证据。"""
    text = doc.raw_excerpt or ""
    evidence_id = doc.metadata.get("evidence_id") or 0
    points: list[ContactPointDraft] = []
    for match in EMAIL_RE.findall(text):
        if exclude_generic and match.split("@", 1)[0].lower() in GENERIC_LOCAL_PARTS:
            continue
        points.append(
            ContactPointDraft(
                kind="email", value=match, normalized=match.lower(),
                source_url=doc.source_url, fetched_at=doc.fetched_at, evidence_id=evidence_id,
            )
        )
    for match in PHONE_RE.findall(text):
        normalized = normalize_phone(match.strip())
        if normalized is None:
            continue  # 无法规范化就不输出，禁止猜测
        points.append(
            ContactPointDraft(
                kind="phone", value=match.strip(), normalized=normalized,
                source_url=doc.source_url, fetched_at=doc.fetched_at, evidence_id=evidence_id,
            )
        )
    return points


def extract_title(text: str) -> str | None:
    """只在原文出现职务词时返回命中行；找不到返回 None。"""
    for line in text.splitlines():
        if any(pattern.lower() in line.lower() for pattern in TITLE_PATTERNS):
            return line.strip()[:300] or None
    return None


def filter_suppressed_points(points: list[ContactPointDraft], suppressed_keys: set[str]) -> list[ContactPointDraft]:
    """联系人级 suppression：命中哈希键的邮箱/电话不进入列表、详情、导出与 webhook。"""
    return [p for p in points if suppression_key(p.kind, p.value) not in suppressed_keys]