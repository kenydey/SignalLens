"""API 输入契约（创建 run / 计划 / 反馈 / 拉黑）。"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class IndustryFilterIn(BaseModel):
    scheme: str
    version: str
    include: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    include_descendants: bool = True


class ExclusionsIn(BaseModel):
    domains: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)


class RunCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    offer: str = ""
    keywords: list[str] = Field(default_factory=list, min_length=1)
    countries: list[str] = Field(default_factory=list)
    signal_types: list[str] = Field(default_factory=list)
    time_window_days: int = Field(default=30, ge=1, le=90)
    industry_filter: IndustryFilterIn | None = None
    exclusions: ExclusionsIn = Field(default_factory=ExclusionsIn)
    seed_domains: list[str] = Field(default_factory=list)
    mode: Literal["live", "fixture"] = "live"


class ScheduleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    cron: str | None = None
    interval_seconds: int | None = Field(default=None, ge=60)
    timezone: str = "Asia/Shanghai"
    mode: Literal["live", "fixture"] = "live"
    icp: RunCreate
    overlap_policy: str = "skip"
    misfire_policy: str = "run_once"


class SchedulePatch(BaseModel):
    enabled: bool | None = None
    cron: str | None = None
    next_run_at: str | None = None


class FeedbackCreate(BaseModel):
    opportunity_id: int
    label: str = Field(min_length=1, max_length=40)
    comment: str = ""


class SuppressionCreate(BaseModel):
    type: Literal["domain", "email", "phone"]
    value: str = Field(min_length=1, max_length=320)
    reason: str = ""
