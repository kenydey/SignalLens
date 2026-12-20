"""website_audit_v1 七维审计 taxonomy 与 findings 校验测试。"""
from datetime import UTC, datetime

from signallens.llm import (
    WEBSITE_AUDIT_FINDING_TYPES,
    validate_audit_findings,
)
from signallens.models import Evidence


def _evidence(text: str) -> Evidence:
    return Evidence(
        provider="demo", source_url="https://e.example/x", fetched_at=datetime(2026, 12, 19, tzinfo=UTC),
        content_hash="h", raw_excerpt=text,
    )


def test_taxonomy_matches_seven_dimensions():
    assert WEBSITE_AUDIT_FINDING_TYPES == [
        "title_tag",
        "meta_description",
        "content_indexing",
        "broken_element",
        "social_links",
        "language_mismatch",
        "schema",
    ]


def test_invalid_type_and_severity_dropped():
    evidence = _evidence("公司官网标题为 Home，缺少品牌关键词。")
    payload = {
        "findings": [
            {
                "type": "seo_score",
                "severity": "high",
                "detail": "非法类型",
                "evidence": "Home",
                "evidence_id": 1,
            },
            {
                "type": "title_tag",
                "severity": "critical",
                "detail": "非法档位",
                "evidence": "Home",
                "evidence_id": 1,
            },
            {
                "type": "title_tag",
                "severity": "low",
                "detail": "缺证据 id",
                "evidence": "Home",
            },
            {
                "type": "title_tag",
                "severity": "high",
                "detail": "标题太短",
                "evidence": "标题为 Home",
                "evidence_id": 1,
            },
        ]
    }
    kept = validate_audit_findings(payload, {1: evidence})
    assert len(kept) == 1
    assert kept[0]["type"] == "title_tag"
    assert kept[0]["severity"] == "high"


def test_evidence_not_matching_raw_excerpt_dropped():
    evidence = _evidence("公司官网标题为 Home。")
    payload = {
        "findings": [
            {
                "type": "title_tag",
                "severity": "medium",
                "detail": "伪造引文",
                "evidence": "不存在的句子",
                "evidence_id": 1,
            },
            {
                "type": "schema",
                "severity": "low",
                "detail": "缺结构化数据",
                "evidence": "公司官网标题为 Home。",
                "evidence_id": 1,
            },
        ]
    }
    kept = validate_audit_findings(payload, {1: evidence})
    assert [f["type"] for f in kept] == ["schema"]


def test_valid_finding_kept_with_normalized_offsets():
    evidence = _evidence("公司官网标题为 Home。")
    payload = {
        "findings": [
            {
                "type": "title_tag",
                "severity": "high",
                "detail": "标题太短",
                "evidence": "官网标题为 Home",
                "evidence_id": 1,
            }
        ]
    }
    kept = validate_audit_findings(payload, {1: evidence})
    assert len(kept) == 1
    finding = kept[0]
    assert finding["detail"] == "标题太短"
    assert finding["evidence"] == "官网标题为 Home"
    offsets = finding["normalized_offsets"]
    assert isinstance(offsets, list)
    assert len(offsets) == 2
    assert offsets[0] < offsets[1]


def test_empty_payload_returns_empty_list():
    assert validate_audit_findings({}, {}) == []
    assert validate_audit_findings({"findings": None}, {}) == []
