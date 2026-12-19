"""公开 ATS 职位板测试。"""
import asyncio

import httpx
import pytest
import respx

from signallens.config import Settings
from signallens.providers.base import RunContext
from signallens.providers.public_ats import PublicAtsProvider


def _settings(tmp_path) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path)


def test_greenhouse_board_parses(tmp_path):
    payload = {
        "jobs": [
            {"title": "销售工程师", "absolute_url": "https://boards.greenhouse.io/x/jobs/1",
             "location": {"name": "上海"}, "updated_at": "2026-12-01T00:00:00Z"},
        ]
    }
    with respx.mock:
        respx.get("https://boards-api.greenhouse.io/v1/boards/acme/jobs").mock(
            return_value=httpx.Response(200, json=payload)
        )
        hits = asyncio.run(
            PublicAtsProvider("acme").search("招聘", RunContext(), _settings(tmp_path))
        )
    assert len(hits) == 1
    assert hits[0].title == "销售工程师"
    assert hits[0].url.startswith("https://boards.greenhouse.io")


def test_ats_refuses_guessed_token():
    with pytest.raises(ValueError):
        PublicAtsProvider("")
    with pytest.raises(ValueError):
        PublicAtsProvider("x", kind="workable")
