"""文本相似度与去重小工具（源自 opengtm MIT 的 token 签名与 shingle/Jaccard 思路）。"""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def token_signature(text: str) -> str:
    """排序后的 token 集合签名；用于“词序不同但词相同”的近似去重。"""
    tokens = sorted({token for token in text.lower().split() if token})
    return " ".join(tokens)


def dedupe_by_key[T](items: list[T], key: Callable[[T], str]) -> tuple[list[T], int]:
    """按规范化键去重（保持首现顺序）；返回 (去重后列表, 被去除数量)。"""
    seen: set[str] = set()
    kept: list[T] = []
    dropped = 0
    for item in items:
        k = key(item)
        if k in seen:
            dropped += 1
            continue
        seen.add(k)
        kept.append(item)
    return kept, dropped


def shingles(text: str, k: int = 5) -> set[str]:
    """字符级 k-gram shingle（源自 opengtm blog.py 的 5-gram 去重思路）。"""
    compact = " ".join(text.split())
    if len(compact) < k:
        return {compact} if compact else set()
    return {compact[i:i + k] for i in range(len(compact) - k + 1)}


def jaccard_similarity(a: str, b: str, k: int = 5) -> float:
    """shingle 集合的 Jaccard 相似度，范围 [0, 1]。"""
    set_a = shingles(a, k)
    set_b = shingles(b, k)
    union = set_a | set_b
    if not union:
        return 0.0
    return len(set_a & set_b) / len(union)