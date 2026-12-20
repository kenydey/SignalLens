"""API 输入契约（创建 run / 计划 / 反馈 / 拉黑）。"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class IndustryFilterIn(BaseModel):
    scheme: str
    version: str
    include: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    include_descendants: bool = True


class ExclusionsIn(BaseModel):
    domains: list[str] = Field(default_factory=list, max_length=500)
    keywords: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("domains")
    @classmethod
    def _domains_bounded(cls, value: list[str]) -> list[str]:
        for item in value:
            if len(item) > 255:
                raise ValueError("单个排除域名不能超过 255 字符")
        return value

    @field_validator("keywords")
    @classmethod
    def _keywords_bounded(cls, value: list[str]) -> list[str]:
        for item in value:
            if len(item) > 100:
                raise ValueError("单个排除关键词不能超过 100 字符")
        return value


class RunCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    offer: str = Field(default="", max_length=2000)
    keywords: list[str] = Field(default_factory=list, min_length=1, max_length=50)
    countries: list[str] = Field(default_factory=list, max_length=50)
    signal_types: list[str] = Field(default_factory=list, max_length=20)
    time_window_days: int = Field(default=30, ge=1, le=90)
    industry_filter: IndustryFilterIn | None = None
    exclusions: ExclusionsIn = Field(default_factory=ExclusionsIn)
    seed_domains: list[str] = Field(default_factory=list, max_length=1000)
    mode: Literal["live", "fixture"] = "live"
    enrichment: dict[str, bool] = Field(default_factory=dict)

    @field_validator("enrichment")
    @classmethod
    def _enrichment_keys(cls, value: dict[str, bool]) -> dict[str, bool]:
        for key in value:
            if key not in ("website_health", "sitemap"):
                raise ValueError(f"不支持的富化开关: {key}")
        return value

    @field_validator("keywords", "signal_types")
    @classmethod
    def _short_strings(cls, value: list[str]) -> list[str]:
        for item in value:
            if len(item) > 100:
                raise ValueError("单个关键词/信号类型不能超过 100 字符")
        return value

    @field_validator("seed_domains")
    @classmethod
    def _domains_bounded(cls, value: list[str]) -> list[str]:
        for item in value:
            if len(item) > 255:
                raise ValueError("单个域名不能超过 255 字符")
        return value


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
    comment: str = Field(default="", max_length=2000)


class SuppressionCreate(BaseModel):
    type: Literal["domain", "email", "phone"]
    value: str = Field(min_length=1, max_length=320)
    reason: str = Field(default="", max_length=500)
