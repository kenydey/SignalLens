"""中国媒体 allowlist 与 CCGP 授权路径测试。"""
import asyncio
import json
from pathlib import Path

import httpx
import respx

from signallens.config import Settings
from signallens.providers.base import RunContext
from signallens.providers.china_media import ChinaMediaProvider
from signallens.providers.registry import ProviderBudget, run_search

RSS = "<?xml version=\"1.0\"?><rss version=\"2.0\"><channel><item><title>某公司扩产</title><link>https://m.example.cn/a</link></item></channel></rss>"


def _settings(tmp_path, **kwargs) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path, **kwargs)


def test_china_media_approved_rss_entry(tmp_path, monkeypatch):
    allow = tmp_path / "allow.json"
    allow.write_text(json.dumps({"entries": [{"name": "示例媒体", "kind": "rss", "url": "https://m.example.cn/rss", "terms_status": "approved"}]}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(ChinaMediaProvider, "ALLOWLIST_FILE", allow)
    with respx.mock:
        respx.get("https://m.example.cn/rss").mock(return_value=httpx.Response(200, text=RSS))
        hits = asyncio.run(run_search("china_media", "扩产", RunContext(), _settings(tmp_path, allow_unreviewed_tier1=True)))
    assert len(hits) == 1
    assert hits[0].url == "https://m.example.cn/a"


def test_china_media_empty_allowlist_degrades(tmp_path, monkeypatch):
    allow = tmp_path / "allow.json"
    allow.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setattr(ChinaMediaProvider, "ALLOWLIST_FILE", allow)
    ctx = RunContext()
    hits = asyncio.run(run_search("china_media", "扩产", ctx, _settings(tmp_path)))
    assert hits == []
    assert ctx.warnings


def test_ccgp_authorized_fetch_parses(tmp_path):
    html = (Path(__file__).resolve().parents[4] / "fixtures" / "ccgp_sample.json").read_text(encoding="utf-8")
    payload = json.loads(html)["payload"]
    with respx.mock:
        respx.get("http://search.ccgp.gov.cn/bxsearch").mock(return_value=httpx.Response(200, text=payload))
        hits = asyncio.run(
            run_search("ccgp", "服务器采购", RunContext(), _settings(tmp_path, allow_unreviewed_tier1=True))
        )
    assert len(hits) == 2


def test_budget_stops_after_quota(tmp_path):
    fixture = json.loads((Path(__file__).resolve().parents[4] / "fixtures" / "cninfo_sample.json").read_text(encoding="utf-8"))
    with respx.mock:
        route = respx.post("http://www.cninfo.com.cn/new/hisAnnouncement/query").mock(
            return_value=httpx.Response(200, json=fixture["payload"])
        )
        budget = ProviderBudget(max_queries=1, max_results=1)
        ctx = RunContext()
        first = asyncio.run(run_search("cninfo", "生产基地", ctx, _settings(tmp_path), budget=budget))
        second = asyncio.run(run_search("cninfo", "生产基地", ctx, _settings(tmp_path), budget=budget))
    assert len(first) == 1
    assert second == []
    assert any("预算耗尽" in w["reason"] for w in ctx.warnings)
    assert budget.summary()["used_queries"] == 1
    assert route.call_count == 1