"""CNINFO 与 SEC EDGAR 适配器（录制 fixture）。"""
import asyncio
import json
from pathlib import Path

import httpx
import respx

from signallens.config import Settings
from signallens.providers.base import RunContext
from signallens.providers.cninfo import CninfoProvider
from signallens.providers.sec_edgar import SecEdgarProvider

ROOT = Path(__file__).resolve().parents[4]


def _settings(tmp_path) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path)


def test_cninfo_parses_fixture(tmp_path):
    fixture = json.loads((ROOT / "fixtures" / "cninfo_sample.json").read_text(encoding="utf-8"))
    with respx.mock:
        respx.post("http://www.cninfo.com.cn/new/hisAnnouncement/query").mock(
            return_value=httpx.Response(200, json=fixture["payload"])
        )
        hits = asyncio.run(
            CninfoProvider().search("生产基地", RunContext(), _settings(tmp_path))
        )
    assert len(hits) == 2
    assert hits[0].url.endswith(".PDF")
    assert hits[0].published_at is not None


def test_sec_edgar_parses_fixture(tmp_path):
    fixture = json.loads((ROOT / "fixtures" / "sec_edgar_sample.json").read_text(encoding="utf-8"))
    with respx.mock:
        respx.get("https://efts.sec.gov/LATEST/search-index").mock(
            return_value=httpx.Response(200, json=fixture["payload"])
        )
        hits = asyncio.run(
            SecEdgarProvider().search("factory", RunContext(), _settings(tmp_path))
        )
    assert len(hits) == 1
    assert "Example Corp" in hits[0].title
    assert hits[0].url.startswith("https://www.sec.gov/Archives/")
