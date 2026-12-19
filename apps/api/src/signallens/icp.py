"""ICP 三态匹配与硬门槛（规则引擎，不依赖 LLM）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from signallens.classification import expand_include_descendants


@dataclass
class GateResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)

    @property
    def reason_text(self) -> str:
        return "; ".join(self.reasons)


def industry_match(
    session: Session,
    company_codes: list[tuple[str, str]],  # (scheme, code) 有来源的归属
    icp_filter: dict[str, Any],
) -> str:
    """返回 match / mismatch / unknown；unknown 不算通过硬门槛。"""
    if not company_codes:
        return "unknown"
    scheme = icp_filter.get("scheme", "")
    version = icp_filter.get("version", "")
    include = set(icp_filter.get("include") or [])
    exclude = set(icp_filter.get("exclude") or [])
    descendants = bool(icp_filter.get("include_descendants", False))
    if not scheme or not version or not include:
        return "unknown"
    allowed, unknown = expand_include_descendants(session, scheme, version, include)
    excluded, _ = expand_include_descendants(session, scheme, version, exclude)
    if unknown:
        return "unknown"
    excluded = excluded if descendants else exclude
    company_in_scheme = {code for s, code in company_codes if s == scheme}
    if not company_in_scheme:
        return "unknown"
    hits = (company_in_scheme & allowed) - excluded
    if hits:
        return "match"
    if company_in_scheme & excluded:
        return "mismatch"
    return "mismatch"


def evaluate_hard_gates(
    session: Session,
    company: Any,
    company_industries: list[tuple[str, str]],
    signals: list[Any],
    icp: dict[str, Any],
    *,
    now: datetime | None = None,
    suppressed: bool = False,
) -> GateResult:
    """资格门槛：证据、行业、排除、时间窗、拉黑全部确定性判断。"""
    now = now or datetime.now(UTC)
    result = GateResult(passed=True, reasons=[])

    if suppressed:
        result.passed = False
        result.reasons.append("被 suppression 命中")
        return result
    if not signals:
        result.passed = False
        result.reasons.append("没有证据支撑的信号")
        return result
    for signal in signals:
        if not signal.evidence_id and not getattr(signal, "evidence_refs", None):
            result.passed = False
            result.reasons.append(f"{signal.signal_type} 无 Evidence 绑定")
    window_days = int(icp.get("time_window_days") or 30)
    fresh = [s for s in signals if s.published_at and (now - s.published_at).days <= window_days]
    if not fresh:
        result.passed = False
        result.reasons.append(f"信号均超出 {window_days} 天时间窗或缺少发布时间")

    requested = set(icp.get("signal_types") or [])
    if requested and not ({s.signal_type for s in signals} & requested):
        result.passed = False
        result.reasons.append("没有命中请求的信号类型")

    exclusions = icp.get("exclusions") or {}
    exclude_domains = set(exclusions.get("domains") or [])
    domain = getattr(company, "canonical_domain", None) or getattr(company, "domain", None)
    if domain and domain in exclude_domains:
        result.passed = False
        result.reasons.append("域名在排除列表")

    match = industry_match(session, company_industries, icp.get("industry_filter") or {})
    if match == "unknown":
        result.passed = False
        result.reasons.append("行业匹配 unknown：不能通过硬门槛")
    elif match == "mismatch":
        result.passed = False
        result.reasons.append("行业不匹配 ICP 筛选")

    return result