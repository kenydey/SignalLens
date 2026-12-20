"""版本化评分与 buying_stage 规则。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

SCORE_VERSION = "1"

SIGNAL_TYPE_WEIGHTS: dict[str, float] = {
    "funding": 1.0,
    "contract_award": 1.0,
    "procurement": 0.9,
    "expansion": 0.9,
    "product_launch": 0.7,
    "leadership": 0.7,
    "customer": 0.6,
    "partnership": 0.6,
    "hiring": 0.5,
    "technology": 0.3,
    "regulatory": 0.4,
    "other": 0.2,
}


@dataclass
class ScoreBreakdown:
    total: float
    fit: float
    trigger: float
    confidence: float
    partial_score: bool = False
    available_mask: dict[str, bool] = field(default_factory=dict)
    score_version: str = SCORE_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": round(self.total, 1),
            "fit": round(self.fit, 1),
            "trigger": round(self.trigger, 1),
            "confidence": round(self.confidence, 1),
            "partial_score": self.partial_score,
            "available_signals": self.available_mask,
            "score_version": self.score_version,
        }


def freshness_score(published_at: datetime, now: datetime, window_days: int) -> float:
    """窗口内越新越高；窗口外返回 0。"""
    if published_at is None:
        return 0.0
    age_days = (now - published_at).total_seconds() / 86400
    if age_days < 0 or age_days > window_days:
        return 0.0
    return 1.0 - (age_days / window_days)


def compute_scores(
    *,
    signals: list[Any],
    icp: dict[str, Any],
    fit_conditions: dict[str, str],  # condition -> match|mismatch|unknown
    source_quality: float,
    corroboration: float,
    now: datetime | None = None,
    requested_mask: dict[str, bool] | None = None,
) -> ScoreBreakdown:
    """fit + trigger + confidence；缺失信号维度显式重归一化并标 partial_score。"""
    now = now or datetime.now(UTC)
    window_days = int(icp.get("time_window_days") or 30)

    passed = sum(1 for v in fit_conditions.values() if v == "match")
    known = sum(1 for v in fit_conditions.values() if v in ("match", "mismatch"))
    fit = 100.0 * passed / known if known else 0.0

    mask = requested_mask or {s.signal_type: True for s in signals}
    available = {k: v for k, v in mask.items() if v}
    partial = len(mask) != len(available) and len(mask) > 0
    available_signals = [s for s in signals if available.get(s.signal_type, False)]
    if not available_signals:
        trigger = 0.0
    else:
        weights = [SIGNAL_TYPE_WEIGHTS.get(s.signal_type, 0.3) for s in available_signals]
        freshness = [freshness_score(s.published_at, now, window_days) for s in available_signals]
        weight_sum = sum(weights) or 1.0
        type_score = sum(w * f for w, f in zip(weights, freshness, strict=True)) / weight_sum
        fresh_score = sum(freshness) / len(freshness)
        trigger = 100 * (0.35 * type_score + 0.30 * fresh_score + 0.20 * source_quality + 0.15 * corroboration)
        trigger = max(0.0, min(100.0, trigger))

    total = 0.55 * fit + 0.45 * trigger
    confidence = max(0.0, min(100.0, 0.5 * (source_quality + corroboration) * 100))
    return ScoreBreakdown(
        total=total, fit=fit, trigger=trigger, confidence=confidence,
        partial_score=partial, available_mask=dict(mask),
    )


def buying_stage(signals: list[Any], now: datetime | None = None) -> str:
    """规则标签：trigger / research / decision / unknown（版本化规则）。"""
    now = now or datetime.now(UTC)
    strong = 0
    mid = 0
    decision_hints = 0
    for signal in signals:
        age = (now - signal.published_at).days if signal.published_at else 9999
        if signal.signal_type in {"funding", "contract_award", "procurement", "expansion"}:
            if age <= 90:
                strong += 1
        elif (
            signal.signal_type
            in {"hiring", "product_launch", "leadership", "customer", "partnership", "technology"}
            and age <= 90
        ):
            mid += 1
        if signal.signal_type == "hiring" and any(
            word in signal.attributes.get("title", "") for word in ("总监", "负责人", "director", "vp")
        ):
            decision_hints += 1
    if strong >= 1:
        return "trigger"
    if decision_hints >= 1 and mid >= 2:
        return "decision"
    if mid >= 2:
        return "research"
    return "unknown"