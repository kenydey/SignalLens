"""registry 门禁与 QueryPlan 测试。"""
import asyncio

import httpx
import pytest
import respx

from signallens.config import Settings
from signallens.providers.base import ProviderError, RunContext
from signallens.providers.queryplan import build_query_plan
from signallens.providers.registry import register_provider, run_search
from signallens.providers.sec_edgar import SecEdgarProvider


def _settings(tmp_path) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path)


def test_queryplan_is_bounded_and_deterministic():
    args = {"keywords": ["新工厂", "扩产", "招聘"], "run_kind": "discovery", "provider_order": ["cninfo", "google_news"], "max_queries": 4}
    plan = build_query_plan(**args)
    assert plan.query_count == 4
    assert plan.to_dict()["run_kind"] == "discovery"
    again = build_query_plan(**args)
    assert plan.to_dict() == again.to_dict()


def test_tier1_ccgp_degrades_without_blocking(tmp_path):
    settings = _settings(tmp_path)
    ctx = RunContext()
    hits = asyncio.run(run_search("ccgp", "服务器采购", ctx, settings))
    assert hits == []
    assert any("条款" in w["reason"] for w in ctx.warnings)


def test_tier1_allowed_when_reviewed(tmp_path):
    settings = Settings(http_min_interval_seconds=0, data_dir=tmp_path, allow_unreviewed_tier1=True)
    ctx = RunContext()
    with respx.mock:
        respx.get("http://search.ccgp.gov.cn/bxsearch").mock(return_value=httpx.Response(500))
        hits = asyncio.run(run_search("ccgp", "服务器采购", ctx, settings))
    assert hits == []
    assert ctx.warnings


def test_optional_provider_without_key_raises(tmp_path):
    with pytest.raises(ProviderError):
        asyncio.run(run_search("tavily", "test", RunContext(), _settings(tmp_path)))


def test_register_duplicate_rejected():
    with pytest.raises(ValueError):
        register_provider(SecEdgarProvider())