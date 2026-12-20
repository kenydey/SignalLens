"""分层封顶评分计算器（源自 opengtm analytics.py 的 min(层 cap, 基础分) 模式，MIT）。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Cap:
    name: str
    max_score: float
    triggered: bool = True


def apply_caps(base_score: float, caps: list[Cap], floor: float = 0.0) -> tuple[float, str | None]:
    """final = min(base, 各 cap 上限)；返回 (最终分, 触发限制的层名或 None)。"""
    final = max(floor, base_score)
    limiting: str | None = None
    for cap in caps:
        if not cap.triggered:
            continue
        if final > cap.max_score:
            final = cap.max_score
            limiting = cap.name
    return final, limiting