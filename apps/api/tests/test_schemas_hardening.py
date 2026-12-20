"""输入硬化测试（P1-G，源自 bricks provider-tools/routes.ts 常量思路，独立实现）。"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from signallens.schemas_api import FeedbackCreate, RunCreate, ScheduleCreate, SuppressionCreate


def _valid() -> dict:
    return {"name": "x", "keywords": ["k"], "mode": "fixture"}


def test_keywords_bounded():
    payload = _valid()
    payload["keywords"] = ["k"] * 51
    with pytest.raises(ValidationError):
        RunCreate(**payload)
    payload["keywords"] = ["k" * 101]
    with pytest.raises(ValidationError):
        RunCreate(**payload)


def test_seed_domains_bounded():
    payload = _valid()
    payload["seed_domains"] = ["d" * 256]
    with pytest.raises(ValidationError):
        RunCreate(**payload)


def test_exclusions_bounded():
    payload = _valid()
    payload["exclusions"] = {"domains": ["d" * 256], "keywords": []}
    with pytest.raises(ValidationError):
        RunCreate(**payload)


def test_feedback_comment_bounded():
    with pytest.raises(ValidationError):
        FeedbackCreate(opportunity_id=1, label="relevant", comment="c" * 2001)


def test_suppression_reason_bounded():
    with pytest.raises(ValidationError):
        SuppressionCreate(type="domain", value="example.com", reason="r" * 501)


def test_schedule_valid():
    schedule = ScheduleCreate(
        name="s", cron="0 9 * * *", icp=RunCreate(**_valid()),
    )
    assert schedule.timezone == "Asia/Shanghai"
