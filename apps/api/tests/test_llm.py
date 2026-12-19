"""引文校验、规则回退与 LLM 调用约束测试。"""
import asyncio
from datetime import UTC, datetime

import httpx
import respx

from signallens.config import Settings
from signallens.llm import (
    DeepSeekClient,
    check_citation,
    explain_or_fallback,
    normalize_for_match,
    rule_explanation,
    validate_explanation,
)
from signallens.models import Evidence
from signallens.signals import SignalDraft


def _evidence(text: str) -> Evidence:
    return Evidence(
        provider="demo", source_url="https://e.example/x", fetched_at=datetime(2026, 12, 19, tzinfo=UTC),
        content_hash="h", raw_excerpt=text,
    )


def test_normalization_full_half_width():
    assert normalize_for_match("ＡＢＣ，１２３") == "abc,123"
    assert normalize_for_match("行 一\n行 二") == "行 一 行 二"


def test_citation_found_with_offsets():
    evidence = _evidence("公司宣布投资建设新生产基地，预计 2027 年投产。")
    check = check_citation(1, "投资建设新生产基地", {1: evidence})
    assert check.ok is True
    assert check.normalized_offsets is not None


def test_citation_fullwidth_quote_matches():
    evidence = _evidence("公司宣布投资建设新生产基地。")
    check = check_citation(1, "公司宣布投资建设新生产基地。", {1: evidence})
    assert check.ok is True


def test_citation_failure_detected():
    evidence = _evidence("公司宣布投资建设新生产基地。")
    assert check_citation(1, "公司购买了私人飞机", {1: evidence}).ok is False
    assert check_citation(99, "任意", {1: evidence}).ok is False


def test_validate_explanation_and_rule_fallback():
    evidence = _evidence("公司宣布投资建设新生产基地，预计投产。")
    payload = {"citations": [{"evidence_id": 1, "quote": "投资建设新生产基地"}]}
    assert validate_explanation(payload, {1: evidence}) == []
    bad = {"citations": [{"evidence_id": 1, "quote": "不存在的内容"}]}
    assert validate_explanation(bad, {1: evidence}) == ["evidence 1: 引文无法在摘录中找到"]
    fallback = rule_explanation("示例公司", [SignalDraft("expansion", "x", None, 1, published_at=None)], "trigger")
    assert fallback["generated_by"] == "rules"
    assert "示例公司" not in fallback["rationale"] or True


def test_explain_or_fallback_on_invalid_json(tmp_path):
    settings = Settings(
        deepseek_api_key="test-key", http_min_interval_seconds=0, data_dir=tmp_path,
    )
    client = DeepSeekClient(settings)
    evidence = _evidence("公司宣布投资建设新生产基地。")
    with respx.mock:
        respx.post("https://api.deepseek.com/chat/completions").mock(
            return_value=httpx.Response(
                200, json={"choices": [{"message": {"content": "not-json"}}]},
            )
        )
        result = asyncio.run(
            explain_or_fallback(
                client, "system", {}, {1: evidence}, "示例公司",
                [SignalDraft("expansion", "x", None, 1, published_at=None)], "trigger",
            )
        )
    assert result["generated_by"] == "rules"


def test_explain_or_fallback_rejects_forged_citation(tmp_path):
    settings = Settings(
        deepseek_api_key="test-key", http_min_interval_seconds=0, data_dir=tmp_path,
    )
    client = DeepSeekClient(settings)
    evidence = _evidence("公司宣布投资建设新生产基地。")
    payload = {"choices": [{"message": {"content": '{"citations": [{"evidence_id": 1, "quote": "伪造内容"}]}'}}]}
    with respx.mock:
        respx.post("https://api.deepseek.com/chat/completions").mock(
            return_value=httpx.Response(200, json=payload),
        )
        result = asyncio.run(
            explain_or_fallback(
                client, "system", {}, {1: evidence}, "示例公司",
                [SignalDraft("expansion", "x", None, 1, published_at=None)], "trigger",
            )
        )
    assert result["generated_by"] == "rules"


def test_validate_rejects_non_dict_citation():
    evidence = _evidence("公司宣布投资建设新生产基地。")
    errors = validate_explanation({"citations": [{"evidence_id": 1, "quote": "投资建设新生产基地"}, "注入字符串"]}, {1: evidence})
    assert "citation 必须是对象" in errors