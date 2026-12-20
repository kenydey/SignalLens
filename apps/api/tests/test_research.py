"""Deep Research orchestrator：去重、partial/respin、enrich 与引文清洗（离线桩）。"""
import asyncio
from datetime import UTC, datetime

from signallens.providers.base import FetchedDocument
from signallens.research import ResearchCaps, default_keyword_plan, run_schema_research


def _doc(url, excerpt):
    return FetchedDocument(
        provider="stub",
        source_url=url,
        canonical_url=url,
        title="t",
        published_at=datetime(2026, 12, 19, tzinfo=UTC),
        raw_excerpt=excerpt,
    )


def _run(**kwargs):
    return asyncio.run(run_schema_research(**kwargs))


def _caps(**overrides):
    values = {"max_sources": 6, "max_rounds": 3, "max_records": 50, "max_respins": 1, "target_count": 3}
    values.update(overrides)
    return ResearchCaps(**values)


def test_dedupe_by_url_identity():
    async def search(query):
        if query == "q1":
            return [_doc("https://a.example/1", "示例科技 深圳工厂")]
        return []

    async def extract(doc):
        return [
            {"url": doc.source_url, "name": "示例科技"},
            {"url": doc.source_url, "name": "示例科技"},
            {"url": "https://b.example/2", "name": "深圳工厂"},
        ]

    result = _run(
        goal="find suppliers",
        fields=["url", "name"],
        identity_columns=["url"],
        caps=_caps(max_respins=0),
        search=search,
        extract=extract,
        keyword_fn=lambda goal: [["q1"]],
    )
    urls = [record["url"] for record in result["records"]]
    assert urls == ["https://a.example/1", "https://b.example/2"]
    assert result["partial"] is True  # 2 < 3 且无 respin
    assert result["rounds_used"] == 1
    assert result["sources_used"] == 1


def test_respin_reaches_target():
    async def search(query):
        if query == "q1":
            return [_doc("https://a.example/1", "示例科技 深圳工厂")]
        if query == "find suppliers":
            return [_doc("https://b.example/2", "上海制造 北京贸易")]
        return []

    async def extract(doc):
        if doc.source_url.startswith("https://a"):
            return [{"url": doc.source_url, "name": "示例科技"}]
        return [
            {"url": doc.source_url, "name": "上海制造"},
            {"url": "https://c.example/3", "name": "北京贸易"},
        ]

    result = _run(
        goal="find suppliers",
        fields=["url", "name"],
        identity_columns=["url"],
        caps=_caps(),
        search=search,
        extract=extract,
        keyword_fn=lambda goal: [["q1"], ["q2"]],
    )
    assert len(result["records"]) == 3
    assert result["partial"] is False
    assert result["rounds_used"] == 3  # 2 计划轮 + 1 respin
    assert result["sources_used"] == 2


def test_partial_true_when_target_unreachable():
    async def search(query):
        if query == "q1":
            return [_doc("https://a.example/1", "示例科技")]
        return []

    async def extract(doc):
        return [{"url": doc.source_url, "name": "示例科技"}]

    result = _run(
        goal="find suppliers",
        fields=["url", "name"],
        identity_columns=["url"],
        caps=_caps(max_rounds=1, max_respins=1),
        search=search,
        extract=extract,
        keyword_fn=lambda goal: [["q1"]],
    )
    assert len(result["records"]) == 1
    assert result["partial"] is True
    assert result["rounds_used"] == 2  # 1 计划 + 1 respin
    assert "error" not in result


def test_enrich_nonempty_wins_identity_protected():
    async def search(query):
        return [_doc("https://a.example/1", "示例科技 深圳")]

    async def extract(doc):
        return [{"url": "https://a.example/1", "name": "示例科技", "city": "深圳"}]

    async def enrich(records):
        return [
            {"url": "https://evil.example/9", "name": "", "city": "上海"},
            {"url": "https://a.example/1", "name": "", "city": "上海"},
        ]

    result = _run(
        goal="g",
        fields=["url", "name", "city"],
        identity_columns=["url"],
        caps=_caps(target_count=1, max_rounds=1, max_respins=0),
        search=search,
        extract=extract,
        enrich=enrich,
        keyword_fn=lambda goal: [["q1"]],
    )
    record = result["records"][0]
    assert record["url"] == "https://a.example/1"  # 身份列不可改（恶意 patch 被忽略）
    assert record["name"] == "示例科技"  # 空 patch 值不覆盖
    assert record["city"] == "上海"  # 非空胜出
    assert result["partial"] is False


def test_extract_field_not_in_excerpt_blanked():
    async def search(query):
        return [_doc("https://a.example/1", "示例科技 深圳")]

    async def extract(doc):
        return [{"url": "https://a.example/1", "name": "示例科技", "city": "广州"}]

    result = _run(
        goal="g",
        fields=["url", "name", "city"],
        identity_columns=["url"],
        caps=_caps(target_count=1, max_rounds=1, max_respins=0),
        search=search,
        extract=extract,
        keyword_fn=lambda goal: [["q1"]],
    )
    record = result["records"][0]
    assert record["name"] == "示例科技"
    assert record["city"] == ""  # 未命中原文 → 置空而非丢弃整行


def test_search_completely_unavailable_returns_error():
    async def search(query):
        raise RuntimeError("offline")

    async def extract(doc):
        return [{"url": "u", "name": "x"}]

    result = _run(
        goal="g",
        fields=["url", "name"],
        identity_columns=["url"],
        caps=_caps(max_rounds=1, max_respins=0),
        search=search,
        extract=extract,
        keyword_fn=lambda goal: [["q1"]],
    )
    assert result["records"] == []
    assert "error" in result
    assert result["partial"] is True


def test_capped_when_max_records_reached():
    async def search(query):
        return [_doc("https://a.example/1", "示例科技 深圳工厂 上海制造 北京贸易")]

    async def extract(doc):
        return [{"url": f"https://r{i}.example/", "name": "示例科技"} for i in range(5)]

    result = _run(
        goal="g",
        fields=["url", "name"],
        identity_columns=["url"],
        caps=_caps(max_records=2, max_rounds=1, max_respins=0),
        search=search,
        extract=extract,
        keyword_fn=lambda goal: [["q1"]],
    )
    assert len(result["records"]) == 2
    assert result["capped"] is True


def test_default_keyword_plan_bounded():
    groups = default_keyword_plan("find fast growing suppliers in shenzhen")
    assert 1 <= len(groups) <= 3
    assert all(q for group in groups for q in group)
    assert groups[0][0] == "find fast growing suppliers in shenzhen"
