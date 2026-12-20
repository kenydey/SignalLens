# SPDX-License-Identifier: Apache-2.0
"""六维 ICP 评分框架：维度分解 + reasons/breakdown + available 掩码。

维度分解与 reasons/breakdown 结构借鉴 opengtm qualify.py
（MIT, Copyright 2026 Federico De Ponte），公式与行业档按 SignalLens 重写：

- 行业档改为查标准码表 IndustryCode（GBT_4754_2017_XG1 / ISIC_REV5）+
  expand_include_descendants 展开；match→满分、mismatch→0、unknown→available=False；
- 其余维度只消费有 Evidence 的输入：每条 reason 带 evidence_id；
- 缺失维度 available=False（不猜、不给默认分），由 mask() 交给 signallens.scoring
  做 available_signals 重归一化。
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from signallens.classification import expand_include_descendants
from signallens.models import Company, ContactPoint
from signallens.signals import SignalDraft

# 各维度满分（沿用 opengtm qualify.py 的 0-20/25/15/20/10/10 结构）
DIMENSION_MAX: dict[str, float] = {
    "company_size": 20.0,
    "industry_fit": 25.0,
    "digital_maturity": 15.0,
    "pain_signals": 20.0,
    "revenue_signals": 10.0,
    "contact_quality": 10.0,
}

# signal_type → 维度映射（SignalLens 重写：按证据信号类型而非网站审计代理）
REVENUE_SIGNAL_TYPES = frozenset({"procurement", "contract_award", "funding"})
PAIN_SIGNAL_TYPES = frozenset({
    "expansion", "hiring", "leadership", "customer", "partnership",
    "product_launch", "regulatory", "other",
})

# 每条证据信号的档位权重（cap 在维度满分）
PAIN_WEIGHTS: dict[str, float] = {
    "expansion": 6.0, "hiring": 4.0, "leadership": 4.0,
    "customer": 3.0, "partnership": 3.0, "product_launch": 2.0,
    "regulatory": 2.0, "other": 1.0,
}
REVENUE_WEIGHTS: dict[str, float] = {
    "procurement": 6.0, "contract_award": 6.0, "funding": 4.0,
}


def _dim(max_score: float) -> dict[str, Any]:
    return {"score": 0.0, "max": max_score, "reasons": [], "available": False}


def _evidence_signals(signals: list[SignalDraft]) -> list[SignalDraft]:
    """只消费绑定了 Evidence 的信号（SignalLens 不变量：无 Evidence 不产出）。"""
    return [s for s in signals if s.evidence_id is not None]


def _in_window(signal: SignalDraft, now: datetime, window_days: int) -> bool:
    """窗口内的信号才计入维度；无发布时间不因窗口被剔除。"""
    if signal.published_at is None:
        return True
    age_days = (now - signal.published_at).total_seconds() / 86400
    return 0 <= age_days <= window_days


def _company_size_dim(company: Company, evidence_count: int) -> dict[str, Any]:
    """company_size：aliases/external_ids 有来源才给低分，否则 available=False。"""
    result = _dim(DIMENSION_MAX["company_size"])
    aliases = list(company.aliases or [])
    external_ids = dict(company.external_ids or {})
    if not aliases and not external_ids:
        result["reasons"] = ["无来源佐证公司规模（aliases/external_ids 缺失）"]
        return result
    result["available"] = True
    points = 0.0
    if aliases:
        points += 6.0
        result["reasons"].append(f"别名 {len(aliases)} 个（有来源）")
    if external_ids:
        points += 6.0
        result["reasons"].append(f"外部 ID: {sorted(external_ids.keys())}")
    if evidence_count > 0:
        points += min(8.0, 2.0 * evidence_count)
        result["reasons"].append(f"{evidence_count} 条证据佐证")
    result["score"] = min(DIMENSION_MAX["company_size"], points)
    return result


def _industry_dim(
    session: Session, industries: list[tuple[str, str]], icp_filter: dict[str, Any],
) -> dict[str, Any]:
    """industry_fit：标准码表 + 后代展开；match→满分、mismatch→0、unknown→不可用。"""
    result = _dim(DIMENSION_MAX["industry_fit"])
    if not industries:
        result["reasons"] = ["行业归属缺失（无有来源的行业码）"]
        return result
    scheme = icp_filter.get("scheme", "")
    version = icp_filter.get("version", "")
    include = set(icp_filter.get("include") or [])
    exclude = set(icp_filter.get("exclude") or [])
    descendants = bool(icp_filter.get("include_descendants", False))
    if not scheme or not version or not include:
        result["reasons"] = ["ICP 未配置标准行业码筛选"]
        return result
    allowed, unknown = expand_include_descendants(session, scheme, version, include)
    if unknown:
        result["reasons"] = [f"行业码表缺失: {sorted(unknown)}"]
        return result
    excluded, _ = expand_include_descendants(session, scheme, version, exclude)
    if not descendants:
        excluded = exclude
    company_in_scheme = {code for s, code in industries if s == scheme}
    if not company_in_scheme:
        result["reasons"] = [f"公司行业码不在 {scheme} 方案内"]
        return result
    result["available"] = True
    hits = (company_in_scheme & allowed) - excluded
    if hits:
        result["score"] = DIMENSION_MAX["industry_fit"]
        suffix = "（含后代展开）" if descendants else ""
        result["reasons"] = [f"命中行业码 {sorted(hits)}{suffix}"]
    elif company_in_scheme & excluded:
        result["reasons"] = [f"行业码 {sorted(company_in_scheme & excluded)} 在排除列表"]
    else:
        result["reasons"] = [f"行业码 {sorted(company_in_scheme)} 不在 ICP 范围内"]
    return result


def _signal_dim(
    signals: list[SignalDraft], signal_types: frozenset[str], weights: dict[str, float],
    label: str, max_score: float, now: datetime, window_days: int,
) -> dict[str, Any]:
    """pain/revenue：证据信号按类型权重计分；每条 reason 带 evidence_id。"""
    result = _dim(max_score)
    hits = [
        s for s in _evidence_signals(signals)
        if s.signal_type in signal_types and _in_window(s, now, window_days)
    ]
    if not hits:
        result["reasons"] = [f"无有证据的{label}信号"]
        return result
    result["available"] = True
    total = 0.0
    ordered = sorted(hits, key=lambda s: (s.signal_type, s.evidence_id or 0))
    for signal in ordered:
        total += weights.get(signal.signal_type, 1.0)
        result["reasons"].append(f"{signal.signal_type} 信号（evidence {signal.evidence_id}）")
    result["score"] = min(max_score, total)
    return result


def _digital_maturity_dim(
    signals: list[SignalDraft], now: datetime, window_days: int,
) -> dict[str, Any]:
    """digital_maturity：technology 证据信号佐证；缺失不可用。"""
    return _signal_dim(
        signals, frozenset({"technology"}), {"technology": 5.0},
        "digital_maturity", DIMENSION_MAX["digital_maturity"], now, window_days,
    )


def _contact_dim(contacts: list[ContactPoint]) -> dict[str, Any]:
    """contact_quality：只计公开页面上实际出现的邮箱/电话/来源 URL；无联系人不给分。"""
    result = _dim(DIMENSION_MAX["contact_quality"])
    if not contacts:
        result["reasons"] = ["未找到"]
        return result
    result["available"] = True
    points = 0.0
    emails = sorted({c.value for c in contacts if c.kind == "email"})
    phones = sorted({c.value for c in contacts if c.kind == "phone"})
    sources = sorted({c.source_url for c in contacts if c.source_url})
    if emails:
        points += 4.0
        result["reasons"].append(f"公开邮箱 {len(emails)} 个")
    if phones:
        points += 3.0
        result["reasons"].append(f"公开电话 {len(phones)} 个")
    if sources:
        points += 3.0
        result["reasons"].append(f"来源页面 {len(sources)} 个")
    result["score"] = min(DIMENSION_MAX["contact_quality"], points)
    return result


def score_dimensions(
    session: Session,
    *,
    company: Company,
    industries: list[tuple[str, str]],
    icp: dict[str, Any],
    signals: list[SignalDraft],
    contacts: list[ContactPoint],
    evidence_count: int,
    now: datetime | None = None,
) -> dict[str, dict]:
    """计算六个 ICP 维度；每维 {score, max, reasons, available}，输出确定。"""
    now = now or datetime.now(UTC)
    window_days = int(icp.get("time_window_days") or 30)
    dimensions = {
        "company_size": _company_size_dim(company, evidence_count),
        "industry_fit": _industry_dim(session, industries, icp.get("industry_filter") or {}),
        "digital_maturity": _digital_maturity_dim(signals, now, window_days),
        "pain_signals": _signal_dim(
            signals, PAIN_SIGNAL_TYPES, PAIN_WEIGHTS, "pain",
            DIMENSION_MAX["pain_signals"], now, window_days,
        ),
        "revenue_signals": _signal_dim(
            signals, REVENUE_SIGNAL_TYPES, REVENUE_WEIGHTS, "revenue",
            DIMENSION_MAX["revenue_signals"], now, window_days,
        ),
        "contact_quality": _contact_dim(contacts),
    }
    return dimensions


def mask(dimensions: dict[str, dict]) -> dict[str, dict]:
    """把 available 维度的信号类型权重集合交给 signallens.scoring 做重归一化。

    返回 {"signal_types": {signal_type: bool}}，与 compute_scores 的 requested_mask 兼容。
    """
    pain_ok = bool(dimensions.get("pain_signals", {}).get("available"))
    revenue_ok = bool(dimensions.get("revenue_signals", {}).get("available"))
    tech_ok = bool(dimensions.get("digital_maturity", {}).get("available"))
    signal_types: dict[str, bool] = {}
    for signal_type in sorted(PAIN_SIGNAL_TYPES):
        signal_types[signal_type] = pain_ok
    for signal_type in sorted(REVENUE_SIGNAL_TYPES):
        signal_types[signal_type] = revenue_ok
    signal_types["technology"] = tech_ok
    return {"signal_types": signal_types}
