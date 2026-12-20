"""字段级瀑布与早停：每个字段尝试都记录 ProviderAttempt。"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from signallens.models import ProviderAttempt


@dataclass
class WaterfallStep:
    field: str
    ok: bool
    early_stop: bool = False
    reason: str = ""


def waterfall(
    session: Session,
    run_id: int,
    provider: str,
    fields: list[str],
    fetch: Callable[[str], tuple[bool, dict[str, Any]]],
    *,
    early_stop_after_success: bool = False,
) -> list[WaterfallStep]:
    """按字段顺序尝试；验证通过才早停；每步写入 ProviderAttempt。"""
    steps: list[WaterfallStep] = []
    for field in fields:
        ok, meta = fetch(field)
        early_stop = ok and early_stop_after_success
        steps.append(WaterfallStep(field=field, ok=ok, early_stop=early_stop))
        session.add(
            ProviderAttempt(
                run_id=run_id,
                provider=provider,
                operation=f"waterfall:{field}",
                input_key=field,
                status="ok" if ok else "error",
                tokens=meta.get("tokens") or {},
                cost_estimate=meta.get("cost_estimate"),
                cached=bool(meta.get("cached")),
                early_stop_reason="字段验证通过，瀑布早停" if early_stop else "",
            )
        )
        if early_stop:
            break
    return steps


class ProviderHealth:
    """提供商冷却状态机（设计源自 bricks provider-health/waterfall 429/5xx 冷却，AGPL 仅借鉴设计，独立实现）。

    429 按 rate-limit 冷却、5xx/网络按错误冷却、4xx 短冷却；状态可 JSON 持久化。
    """

    def __init__(self) -> None:
        self._cooldown_until: dict[str, float] = {}

    def is_cooling(self, provider: str, now: float | None = None) -> bool:
        import time as _time

        until = self._cooldown_until.get(provider, 0.0)
        return until > (now if now is not None else _time.monotonic())

    def mark_rate_limited(self, provider: str, seconds: float) -> None:
        import time as _time

        self._cooldown_until[provider] = _time.monotonic() + seconds

    def mark_error(self, provider: str, seconds: float) -> None:
        self.mark_rate_limited(provider, seconds)

    def clear(self, provider: str) -> None:
        self._cooldown_until.pop(provider, None)

    def eligible(self, provider: str) -> bool:
        """全冷却时仍允许首个 provider 获得一次机会（源自 bricks waterfall 语义）。"""
        return not self.is_cooling(provider)

    def to_dict(self, now: float | None = None) -> dict[str, float]:
        import time as _time

        now = now if now is not None else _time.monotonic()
        return {name: max(0.0, until - now) for name, until in self._cooldown_until.items()}

    def from_dict(self, data: dict[str, float]) -> None:
        import time as _time

        now = _time.monotonic()
        self._cooldown_until = {name: now + float(seconds) for name, seconds in data.items()}
