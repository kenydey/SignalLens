# SPDX-License-Identifier: AGPL-3.0-only
# Ported verbatim (TypeScript → Python) from BraaMohammed/bricks,
# api/bricks-api/lib/deep-research/output-schema.ts 的身份规范化与去重/富化函数。
# bricks is AGPL-3.0-only；完整条款见 LICENSES/AGPL-3.0.txt。
"""身份列驱动的记录规范化、去重与确定性 left-join 富化（schema 驱动，无硬编码字段）。"""
from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlparse


def as_string(value: Any) -> str:
    """对应 bricks asString。"""
    if isinstance(value, str):
        return value.strip()
    if value is None:
        return ""
    if isinstance(value, (int, float, bool)):
        return str(value)
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


def normalize_identity_part(value: str) -> str:
    """对应 bricks normalizeIdentityPart：保守 URL 规范化，无模糊/后缀剥离。"""
    trimmed = value.strip()
    if not trimmed:
        return ""
    try:
        parsed = urlparse(trimmed)
        if parsed.scheme not in ("http", "https"):
            return trimmed.lower()
        pathname = parsed.path.rstrip("/")
        query = f"?{parsed.query}" if parsed.query else ""
        fragment = f"#{parsed.fragment}" if parsed.fragment else ""
        return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{pathname}{query}{fragment}"
    except ValueError:
        return trimmed.lower()


def identity_key_for_record(record: dict[str, str], identity_columns: list[str]) -> str | None:
    """对应 bricks identityKeyForRecord：复合身份键；任一列空白返回 None。"""
    if not identity_columns:
        return None
    parts = [normalize_identity_part(record.get(column, "")) for column in identity_columns]
    if any(not part for part in parts):
        return None
    return json.dumps(parts, ensure_ascii=False)


def whole_record_key(record: dict[str, str], fields: list[str]) -> str:
    """对应 bricks wholeRecordKey：零身份列或空白身份时的整行兜底。"""
    return json.dumps([record.get(field, "") for field in fields], ensure_ascii=False)


def dedupe_key_for_record(record: dict[str, str], fields: list[str], identity_columns: list[str]) -> str:
    """对应 bricks dedupeKeyForRecord：identity 优先，整行兜底。"""
    identity = identity_key_for_record(record, identity_columns)
    if identity:
        return f"identity:{identity}"
    return f"record:{whole_record_key(record, fields)}"


def append_unique_records(
    existing: list[dict[str, str]],
    candidates: list[dict[str, str]],
    fields: list[str],
    identity_columns: list[str],
    target_count: int | None = None,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """对应 bricks appendUniqueRecords：只追加唯一行；空白身份/零身份 schema 用整行兜底。"""
    records = [dict(record) for record in existing]
    accepted: list[dict[str, str]] = []
    seen = {dedupe_key_for_record(record, fields, identity_columns) for record in records}
    limit = None if target_count is None else max(len(records), target_count)
    for candidate in candidates:
        if limit is not None and len(records) >= limit:
            break
        key = dedupe_key_for_record(candidate, fields, identity_columns)
        if key in seen:
            continue
        seen.add(key)
        records.append(candidate)
        accepted.append(candidate)
    return records, accepted


def left_join_enrichment_records(
    existing: list[dict[str, str]],
    patches: list[dict[str, str]],
    fields: list[str],
    identity_columns: list[str],
) -> list[dict[str, str]]:
    """对应 bricks leftJoinEnrichmentRecords：按身份列确定性左连接；未知身份忽略；非空值胜出。"""
    records = [dict(record) for record in existing]
    index_by_identity: dict[str, int] = {}
    ambiguous: set[str] = set()
    for index, record in enumerate(records):
        key = identity_key_for_record(record, identity_columns)
        if not key:
            continue
        if key in index_by_identity:
            ambiguous.add(key)
            continue
        index_by_identity[key] = index
    for patch in patches:
        key = identity_key_for_record(patch, identity_columns)
        if not key or key in ambiguous:
            continue
        index = index_by_identity.get(key)
        if index is None:
            continue
        current = records[index]
        for field in fields:
            if field in identity_columns:
                continue
            if patch.get(field):
                current[field] = patch[field]
    return records