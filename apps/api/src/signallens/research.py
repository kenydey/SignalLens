"""Deep Research orchestrator：schema 驱动多轮检索 + coverage reviewer + left-join 富化。

设计借鉴 bricks deep-research（AGPL-3.0-only）的 orchestrator 模式（plan → search →
extract → 去重 → coverage review → enrich），clean-room 实现，未复制其代码。
本模块复用 util/identity.py 的 AGPL 函数（append_unique_records /
left_join_enrichment_records / as_string，其 SPDX 与来源见该文件头，
AGPL 条款见 LICENSES/AGPL-3.0.txt）；本模块其余部分为 Apache-2.0。

安全约束（SignalLens 不变量）：
  - 每条记录的非身份字段值必须能回填到来源文档的 raw_excerpt（check_citation），
    未命中的字段置空而非丢弃整行；
  - 身份列（identity_columns）原样保留、不参与引文校验，且富化时不可被修改；
  - 任何外部异常（search/extract/enrich）按部分结果返回、不抛出；只有 search/extract
    完全不可用时返回空 records + error。
"""
from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from signallens.llm import check_citation
from signallens.providers.base import FetchedDocument
from signallens.util.identity import (
    append_unique_records,
    as_string,
    left_join_enrichment_records,
)


@dataclass
class ResearchCaps:
    """一次 schema 研究的资源上限。"""

    max_sources: int = 6
    max_rounds: int = 3
    max_records: int = 150
    max_respins: int = 2
    target_count: int = 20


SearchFn = Callable[[str], Awaitable[list[FetchedDocument]]]
ExtractFn = Callable[[FetchedDocument], Awaitable[list[dict[str, str]]]]
EnrichFn = Callable[[list[dict[str, str]]], Awaitable[list[dict[str, str]]]]
KeywordFn = Callable[[str], list[list[str]]]


_STOPWORDS = {
    "的", "与", "和", "及", "等", "调研", "分析", "研究", "查找", "搜索",
    "the", "and", "of", "for", "in", "on", "a", "an", "to", "find", "list",
}


def _split_terms(goal: str) -> list[str]:
    return [t for t in re.split(r"[\s,，。;；、:：/]+", goal) if t]


def default_keyword_plan(goal: str) -> list[list[str]]:
    """从 goal 派生 2-3 组查询：整句 + 关键词前段 + 关键词尾段（去重去空，至多 3 组）。"""
    compact = " ".join(goal.split())
    if not compact:
        return [[""]]
    terms = _split_terms(compact)
    keywords = [t for t in terms if t.lower() not in _STOPWORDS]
    groups: list[list[str]] = [[compact]]
    if len(keywords) >= 2:
        groups.append([" ".join(keywords[:2])])
    if len(keywords) >= 3:
        groups.append([" ".join(keywords[-2:])])
    seen: set[str] = set()
    out: list[list[str]] = []
    for group in groups:
        queries = [q for q in group if q and q not in seen]
        for q in queries:
            seen.add(q)
        if queries:
            out.append(queries)
    return out[:3]


def _respin_queries(goal: str, used_queries: set[str]) -> list[str]:
    """coverage reviewer：追加一轮更宽泛查询（整句目标；已用过则退化为去停用词短句）。"""
    compact = " ".join(goal.split())
    if compact and compact not in used_queries:
        return [compact]
    terms = [t for t in _split_terms(compact) if t.lower() not in _STOPWORDS]
    broad = " ".join(terms[:2])
    if broad and broad not in used_queries:
        return [broad]
    return [compact] if compact else []


def _clean_row(
    row: dict[str, str],
    fields: list[str],
    identity_columns: list[str],
    evidence_by_id: dict[int, Any],
) -> dict[str, str] | None:
    """逐字段引文校验：未命中原文的字段置空；字段全空（身份列除外）→ 丢弃整行。"""
    cleaned: dict[str, str] = {}
    for column in identity_columns:
        cleaned[column] = as_string(row.get(column, ""))
    for field in fields:
        if field in cleaned:
            continue  # 身份列不参与引文校验
        value = as_string(row.get(field, ""))
        if value and check_citation(0, value, evidence_by_id).ok:
            cleaned[field] = value
        else:
            cleaned[field] = ""
    if not any(cleaned.get(f) for f in fields if f not in identity_columns):
        return None
    return cleaned


async def run_schema_research(
    *,
    goal: str,
    fields: list[str],
    identity_columns: list[str],
    caps: ResearchCaps,
    search: SearchFn,
    extract: ExtractFn,
    keyword_fn: KeywordFn | None = None,
    enrich: EnrichFn | None = None,
) -> dict:
    """schema 驱动多轮研究；外部异常按部分结果返回，不抛出。

    返回 {records, partial, rounds_used, sources_used, capped}；search/extract 完全不可用
    时 records 为空并附带 error 字段。
    """
    if search is None or extract is None:
        return {
            "records": [], "partial": True, "rounds_used": 0,
            "sources_used": 0, "capped": False, "error": "search/extract 不可用",
        }
    try:
        groups = (keyword_fn or default_keyword_plan)(goal) or []
    except Exception:  # noqa: BLE001 外部注入的 keyword_fn 异常按部分结果处理
        groups = []
    records: list[dict[str, str]] = []
    seen_sources: set[str] = set()
    used_queries: set[str] = set()
    rounds_used = 0
    capped = len(groups) > caps.max_rounds
    search_attempts = 0
    search_failures = 0
    extract_attempts = 0
    extract_failures = 0

    async def _process_round(queries: list[str]) -> None:
        nonlocal records, capped, search_attempts, search_failures
        nonlocal extract_attempts, extract_failures
        for query in queries:
            if len(records) >= caps.target_count:
                return
            used_queries.add(query)
            search_attempts += 1
            try:
                docs = await search(query) or []
            except Exception:  # noqa: BLE001 外部注入的 search 异常不抛出
                search_failures += 1
                continue
            if len(docs) > caps.max_sources:
                capped = True
                docs = docs[: caps.max_sources]
            for doc in docs:
                if len(records) >= caps.target_count:
                    return
                if doc.source_url:
                    seen_sources.add(doc.source_url)
                extract_attempts += 1
                try:
                    rows = await extract(doc) or []
                except Exception:  # noqa: BLE001 外部注入的 extract 异常不抛出
                    extract_failures += 1
                    continue
                evidence_by_id: dict[int, Any] = {0: doc}
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    cleaned = _clean_row(row, fields, identity_columns, evidence_by_id)
                    if cleaned is None:
                        continue
                    records, _accepted = append_unique_records(
                        records, [cleaned], fields, identity_columns, caps.max_records
                    )
                    if len(records) >= caps.max_records:
                        capped = True
                        return

    for group in groups[: caps.max_rounds]:
        await _process_round(group)
        rounds_used += 1
        if len(records) >= caps.target_count:
            break
    # coverage reviewer（规则版）：不足 target 且有余量 → 追加更宽泛查询轮
    respins = 0
    while len(records) < caps.target_count and respins < caps.max_respins:
        await _process_round(_respin_queries(goal, used_queries))
        respins += 1
        rounds_used += 1
    if enrich is not None and records:
        try:
            patches = await enrich([dict(r) for r in records]) or []
            if patches:
                records = left_join_enrichment_records(
                    records, patches, fields, identity_columns
                )
        except Exception:  # noqa: BLE001, S110 富化失败：保留未富化结果
            pass  # 富化失败：保留未富化结果
    partial = len(records) < caps.target_count
    result: dict[str, Any] = {
        "records": records,
        "partial": partial,
        "rounds_used": rounds_used,
        "sources_used": len(seen_sources),
        "capped": capped,
    }
    if not records:
        if search_attempts and search_failures == search_attempts:
            result["error"] = "search 完全不可用"
        elif extract_attempts and extract_failures == extract_attempts:
            result["error"] = "extract 完全不可用"
    return result
