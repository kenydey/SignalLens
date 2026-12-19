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
