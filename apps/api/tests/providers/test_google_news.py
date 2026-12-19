"""Google News RSS adapter 测试（录制 fixture + 缓存）。"""
import asyncio
import json
from pathlib import Path

import httpx
import respx

from signallens.config import Settings
from signallens.providers.base import RunContext
from signallens.providers.google_news import GoogleNewsProvider

FIXTURE = Path(__file__).resolve().parents[4] / "fixtures" / "google_news_sample.json"


def _settings(tmp_path) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path)


def test_google_news_parses_fixture(tmp_path):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    rss_text = fixture["payload"]
    with respx.mock:
        respx.get("https://news.google.com/rss/search").mock(
            return_value=httpx.Response(200, text=rss_text)
        )
        hits = asyncio.run(
            GoogleNewsProvider().search("新工厂", RunContext(), _settings(tmp_path))
        )
    assert len(hits) == 2
    assert hits[0].title.startswith("某装备制造企业")
    assert hits[0].published_at is not None


def test_google_news_cache_hits_once(tmp_path):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    rss_text = fixture["payload"]
    with respx.mock:
        route = respx.get("https://news.google.com/rss/search").mock(
            return_value=httpx.Response(200, text=rss_text)
        )
        settings = _settings(tmp_path)
        provider = GoogleNewsProvider()
        asyncio.run(provider.search("缓存", RunContext(), settings))
        asyncio.run(provider.search("缓存", RunContext(), settings))
        assert route.call_count == 1
