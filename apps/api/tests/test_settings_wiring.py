"""设置生效链路：来源顺序/策略过滤、Serper/SerpApi、LLM 解释接入与回退。"""
from __future__ import annotations

import asyncio
import json
import time

import httpx
import respx
from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.db import Base, build_engine
from signallens.main import create_app
from signallens.pipeline import _run_providers
from signallens.providers.base import RunContext
from signallens.providers.registry import ProviderBudget


def test_run_providers_uses_configured_order_and_policy_filter(tmp_path, monkeypatch):
    from signallens import pipeline

    captured: list[str] = []

    async def fake_run_search(name, query, ctx, settings, policies=None, budget=None):
        captured.append(name)
        return []

    monkeypatch.setattr(pipeline, "run_search", fake_run_search)
    base = {"data_dir": tmp_path, "database_url": "sqlite:///" + (tmp_path / "w.db").as_posix()}
    icp = {"keywords": ["a", "b"]}

    settings = Settings(
        **base,
        search_source_order="tavily,cninfo,google_news,ccgp,duckduckgo_html",
        search_max_queries_per_run=8,
    )
    asyncio.run(_run_providers(settings, icp, RunContext(), ProviderBudget(max_queries=8, max_results=64)))
    assert list(dict.fromkeys(captured)) == ["cninfo", "google_news"]

    captured.clear()
    settings2 = Settings(
        **base,
        search_source_order="tavily,cninfo,google_news,ccgp,duckduckgo_html",
        tavily_api_key="tv-key", allow_unreviewed_tier1=True, search_max_queries_per_run=10,
    )
    asyncio.run(_run_providers(settings2, icp, RunContext(), ProviderBudget(max_queries=10, max_results=100)))
    assert list(dict.fromkeys(captured)) == ["tavily", "cninfo", "google_news", "ccgp", "duckduckgo_html"]

    captured.clear()
    settings3 = Settings(**base, search_source_order="tavily", search_max_queries_per_run=4)
    ctx = RunContext()
    asyncio.run(_run_providers(settings3, icp, ctx, ProviderBudget(max_queries=4, max_results=32)))
    assert captured == []
    assert any("没有可用" in str(w) for w in getattr(ctx, "warnings", []))


def test_serper_and_serpapi_providers(tmp_path):
    from signallens.providers.search_providers import SerpApiProvider, SerperProvider

    settings = Settings(
        data_dir=tmp_path,
        serper_api_key="serper-key", serpapi_api_key="serpapi-key",
        http_min_interval_seconds=0, http_cache_ttl_seconds=0,
    )
    with respx.mock:
        respx.post("https://google.serper.dev/search").mock(
            return_value=httpx.Response(200, json={"organic": [{"title": "T", "link": "https://ex.com/a", "snippet": "S"}]})
        )
        hits = asyncio.run(SerperProvider().search("q", RunContext(), settings))
    assert hits and hits[0].url == "https://ex.com/a" and hits[0].title == "T" and hits[0].provider == "serper"
    with respx.mock:
        respx.get("https://serpapi.com/search.json").mock(
            return_value=httpx.Response(200, json={"organic_results": [{"title": "T2", "link": "https://ex.com/b", "snippet": "S2"}]})
        )
        hits2 = asyncio.run(SerpApiProvider().search("q", RunContext(), settings))
    assert hits2 and hits2[0].url == "https://ex.com/b" and hits2[0].provider == "serpapi"


def _llm_client(tmp_path, **kwargs) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "llm-wire.db").as_posix(),
        data_dir=tmp_path, start_background_workers=True, **kwargs,
    )
    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


def _run_fixture(client: TestClient) -> int:
    token = client.get("/api/v1/bootstrap").json()["token"]
    payload = {
        "name": "LLM 接线", "offer": "降低能耗", "keywords": ["新工厂", "扩产"],
        "signal_types": ["expansion", "hiring"], "time_window_days": 30,
        "industry_filter": {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"], "include_descendants": True},
        "mode": "fixture",
    }
    run_id = client.post("/api/v1/runs", json=payload, headers={"X-SignalLens-Token": token}).json()["id"]
    deadline = time.time() + 30
    while time.time() < deadline:
        if client.get(f"/api/v1/runs/{run_id}").json()["status"] in ("completed", "failed"):
            break
        time.sleep(0.2)
    assert client.get(f"/api/v1/runs/{run_id}").json()["status"] == "completed"
    return run_id


def test_llm_explanation_used_when_enabled_and_cited(tmp_path):
    with _llm_client(tmp_path, llm_enabled="auto", deepseek_api_key="sk-test-key-123456", llm_provider_order="deepseek") as client:
        seen = {"calls": 0}

        def handler(request, *args, **kwargs):
            seen["calls"] += 1
            body = json.loads(request.content)
            user = json.loads(body["messages"][1]["content"])
            evidence = user["evidence"][0]
            content = json.dumps({
                "rationale": "LLM 受约束解释",
                "recommended_next_action": "LLM 下一步",
                "citations": [{"evidence_id": evidence["evidence_id"], "quote": evidence["excerpt"][:12]}],
            }, ensure_ascii=False)
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        with respx.mock:
            respx.post("https://api.deepseek.com/chat/completions").mock(side_effect=handler)
            run_id = _run_fixture(client)
        assert seen["calls"] >= 1
        items = client.get("/api/v1/opportunities", params={"run_id": run_id}).json()["items"]
        assert items and all(item["generated_by"] == "llm" for item in items)
        detail = client.get("/api/v1/opportunities/detail", params={"id": items[0]["id"]}).json()
        assert detail["rationale"] == "LLM 受约束解释"
        assert detail["recommended_next_action"] == "LLM 下一步"
        assert detail["generated_by"] == "llm"


def test_llm_forged_citation_falls_back_to_rules(tmp_path):
    with _llm_client(tmp_path, llm_enabled="auto", deepseek_api_key="sk-test-key-123456", llm_provider_order="deepseek") as client:
        def handler(request, *args, **kwargs):
            body = json.loads(request.content)
            user = json.loads(body["messages"][1]["content"])
            content = json.dumps({
                "rationale": "伪造引用",
                "recommended_next_action": "x",
                "citations": [{"evidence_id": user["evidence"][0]["evidence_id"], "quote": "完全不存在于原文的句子"}],
            }, ensure_ascii=False)
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        with respx.mock:
            respx.post("https://api.deepseek.com/chat/completions").mock(side_effect=handler)
            run_id = _run_fixture(client)
        items = client.get("/api/v1/opportunities", params={"run_id": run_id}).json()["items"]
        assert items
        detail = client.get("/api/v1/opportunities/detail", params={"id": items[0]["id"]}).json()
        assert detail["generated_by"] == "rules"
        assert detail["rationale"].startswith("基于 ")


def test_llm_disabled_never_calls_provider(tmp_path):
    with _llm_client(tmp_path, deepseek_api_key="sk-test-key-123456", llm_provider_order="deepseek") as client:
        with respx.mock(assert_all_called=False) as mock:
            route = mock.post("https://api.deepseek.com/chat/completions").mock(
                return_value=httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})
            )
            run_id = _run_fixture(client)
            assert route.call_count == 0
        items = client.get("/api/v1/opportunities", params={"run_id": run_id}).json()["items"]
        assert items and all(item["generated_by"] == "rules" for item in items)
