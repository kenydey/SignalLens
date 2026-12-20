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
# SPDX-License-Identifier: AGPL-3.0-only（本类）
# Ported verbatim (TypeScript → Python) from BraaMohammed/bricks
# api/bricks-api/app/api/ai/provider-health.ts + waterfall.ts 冷却语义。
CLIENT_ERROR_COOLDOWN_SECONDS = 10.0  # bricks waterfall.ts: 4xx(非429) 短冷却 10_000ms


class ProviderHealth:
    """提供商冷却状态机（bricks provider-health.ts 直译）。

    429 按 cooldownOnRateLimitMs 冷却；4xx(非429) 短冷却 10s；5xx/网络按 cooldownOnErrorMs；
    成功调用 reset 清除。状态可 JSON 持久化。
    """

    def __init__(self) -> None:
        self._cooldown_until: dict[str, float] = {}
        self._reason: dict[str, str] = {}

    def is_cooling(self, provider: str, now: float | None = None) -> bool:
        import time as _time

        until = self._cooldown_until.get(provider, 0.0)
        return until > (now if now is not None else _time.monotonic())

    def mark_rate_limited(self, provider: str, seconds: float) -> None:
        import time as _time

        self._cooldown_until[provider] = _time.monotonic() + seconds
        self._reason[provider] = "rate_limit"

    def mark_error(self, provider: str, seconds: float) -> None:
        import time as _time

        self._cooldown_until[provider] = _time.monotonic() + seconds
        self._reason[provider] = "error"

    def reset(self, provider: str) -> None:
        """对应 bricks health.reset：成功调用清除冷却。"""
        self._cooldown_until.pop(provider, None)
        self._reason.pop(provider, None)

    def clear(self, provider: str) -> None:
        self.reset(provider)

    def eligible(self, provider: str) -> bool:
        return not self.is_cooling(provider)

    def reason(self, provider: str) -> str | None:
        return self._reason.get(provider)

    def to_dict(self, now: float | None = None) -> dict[str, dict[str, float | str]]:
        import time as _time

        now = now if now is not None else _time.monotonic()
        return {
            name: {"remaining_seconds": max(0.0, until - now), "reason": self._reason.get(name, "unknown")}
            for name, until in self._cooldown_until.items()
        }

    def from_dict(self, data: dict[str, dict[str, float | str]]) -> None:
        import time as _time

        now = _time.monotonic()
        for name, entry in data.items():
            self._cooldown_until[name] = now + float(entry["remaining_seconds"])
            self._reason[name] = str(entry.get("reason", "unknown"))
