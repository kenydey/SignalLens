"""设置中心服务：可编辑白名单、校验、密钥掩码、DB 覆盖值落盘与热应用。

优先级：默认值 < .env/环境变量（settings_base） < 设置页保存的覆盖值（app_settings.values）。
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from signallens.config import Settings
from signallens.models import AppSetting

SETTINGS_ROW_ID = 1

# 可在设置页修改的非密钥字段（按分组）
SECTION_FIELDS: dict[str, list[str]] = {
    "llm": [
        "llm_provider_order", "llm_enabled", "deepseek_base_url", "deepseek_model",
        "ollama_base_url", "ollama_model", "llm_request_timeout_seconds",
    ],
    "search": [
        "search_source_order", "search_max_queries_per_run", "search_max_results_per_query",
    ],
    "sources": ["allow_unreviewed_tier1"],
    "network": [
        "robots_unknown_policy", "http_cache_ttl_seconds", "http_min_interval_seconds", "sec_user_agent",
    ],
    "runtime": ["run_hard_timeout_seconds", "export_max_rows"],
    "webhook": ["webhook_url", "webhook_timeout_seconds", "webhook_max_attempts"],
}

VALUE_FIELDS: list[str] = [field for fields in SECTION_FIELDS.values() for field in fields]

SECRET_FIELDS: list[str] = [
    "deepseek_api_key", "tavily_api_key", "brave_search_api_key", "exa_api_key",
    "serper_api_key", "serpapi_api_key", "webhook_secret",
]

SECRET_SECTION: dict[str, str] = {
    "deepseek_api_key": "llm",
    "tavily_api_key": "search",
    "brave_search_api_key": "search",
    "exa_api_key": "search",
    "serper_api_key": "search",
    "serpapi_api_key": "search",
    "webhook_secret": "webhook",
}

READONLY_FIELDS: list[str] = [
    "app_env", "app_host", "app_port", "data_dir", "database_url", "log_level",
    "static_dir", "start_background_workers",
]

EDITABLE_FIELDS: set[str] = set(VALUE_FIELDS) | set(SECRET_FIELDS)


def jsonable_errors(exc: ValidationError) -> list[dict[str, Any]]:
    """pydantic 错误转纯 JSON 可序列化（去掉包含 ValueError 对象的 ctx）。"""
    result: list[dict[str, Any]] = []
    for item in exc.errors():
        result.append({
            "loc": list(item.get("loc", ())),
            "msg": str(item.get("msg", "")),
            "type": str(item.get("type", "")),
        })
    return result


class SettingsValidationError(ValueError):
    def __init__(self, errors: list[dict[str, Any]]):
        super().__init__("settings validation failed")
        self.errors = errors


def _allowed_search_sources() -> set[str]:
    from signallens.providers.registry import REGISTRY

    return {name for name in REGISTRY if name != "company_site"}


def _check_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("必须是 http(s) URL")
    return value.strip()


class SettingsValuesPatch(BaseModel):
    """PUT /settings 的 values 局部补丁（全部可选；显式 null 由路由层拒绝）。"""

    model_config = ConfigDict(extra="forbid")

    llm_provider_order: str | None = None
    llm_enabled: Literal["auto", "off"] | None = None
    deepseek_base_url: str | None = None
    deepseek_model: str | None = Field(default=None, min_length=1, max_length=80)
    ollama_base_url: str | None = None
    ollama_model: str | None = Field(default=None, min_length=1, max_length=80)
    llm_request_timeout_seconds: int | None = Field(default=None, ge=5, le=300)
    search_source_order: str | None = None
    search_max_queries_per_run: int | None = Field(default=None, ge=1, le=50)
    search_max_results_per_query: int | None = Field(default=None, ge=1, le=50)
    allow_unreviewed_tier1: bool | None = None
    robots_unknown_policy: Literal["deny", "allow"] | None = None
    http_cache_ttl_seconds: int | None = Field(default=None, ge=0, le=86400)
    http_min_interval_seconds: float | None = Field(default=None, ge=0, le=10)
    sec_user_agent: str | None = Field(default=None, min_length=3, max_length=200)
    run_hard_timeout_seconds: int | None = Field(default=None, ge=60, le=86400)
    export_max_rows: int | None = Field(default=None, ge=100, le=1000000)
    webhook_url: str | None = Field(default=None, max_length=500)
    webhook_timeout_seconds: int | None = Field(default=None, ge=1, le=60)
    webhook_max_attempts: int | None = Field(default=None, ge=1, le=10)

    @field_validator("llm_provider_order")
    @classmethod
    def _check_llm_order(cls, value: str | None) -> str | None:
        if value is None:
            return None
        names: list[str] = []
        for raw in value.split(","):
            name = raw.strip()
            if not name:
                continue
            if name not in ("deepseek", "ollama"):
                raise ValueError("llm_provider_order 只允许 deepseek / ollama")
            if name not in names:
                names.append(name)
        if not names:
            raise ValueError("llm_provider_order 不能为空")
        return ",".join(names)

    @field_validator("search_source_order")
    @classmethod
    def _check_source_order(cls, value: str | None) -> str | None:
        if value is None:
            return None
        allowed = _allowed_search_sources()
        names: list[str] = []
        for raw in value.split(","):
            name = raw.strip()
            if not name:
                continue
            if name not in allowed:
                raise ValueError("未知搜索来源: " + name)
            if name not in names:
                names.append(name)
        return ",".join(names)

    @field_validator("deepseek_base_url", "ollama_base_url")
    @classmethod
    def _check_url_field(cls, value: str | None) -> str | None:
        return None if value is None else _check_url(value)

    @field_validator("webhook_url")
    @classmethod
    def _check_webhook_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.strip():
            return ""
        return _check_url(value)

    @field_validator("deepseek_model", "ollama_model", "sec_user_agent")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return None if value is None else value.strip()


def validate_values_patch(raw: dict[str, Any]) -> dict[str, Any]:
    """校验 values 局部补丁，返回规范化后的字典；失败抛 SettingsValidationError。"""
    if not isinstance(raw, dict):
        raise SettingsValidationError([{"loc": ["values"], "msg": "values 必须是对象"}])
    try:
        model = SettingsValuesPatch.model_validate(raw)
    except ValidationError as exc:
        raise SettingsValidationError(jsonable_errors(exc)) from exc
    result: dict[str, Any] = {}
    for field in raw:
        value = getattr(model, field)
        if value is None:
            raise SettingsValidationError([{"loc": ["values", field], "msg": "不能为 null（如需恢复默认请用 reset）"}])
        result[field] = value
    return result


def validate_secrets_patch(raw: dict[str, Any]) -> dict[str, str | None]:
    """校验 secrets 补丁：值为 None=清除覆盖；非空字符串=设置；空字符串=错误。"""
    if not isinstance(raw, dict):
        raise SettingsValidationError([{"loc": ["secrets"], "msg": "secrets 必须是对象"}])
    result: dict[str, str | None] = {}
    errors: list[dict[str, Any]] = []
    for field, value in raw.items():
        if field not in SECRET_FIELDS:
            errors.append({"loc": ["secrets", field], "msg": "未知密钥字段"})
            continue
        if value is None:
            result[field] = None
            continue
        if not isinstance(value, str):
            errors.append({"loc": ["secrets", field], "msg": "必须是字符串或 null"})
            continue
        stripped = value.strip()
        if not stripped:
            errors.append({"loc": ["secrets", field], "msg": "不能为空字符串；要清除请传 null"})
            continue
        if len(stripped) > 256:
            errors.append({"loc": ["secrets", field], "msg": "长度不能超过 256"})
            continue
        result[field] = stripped
    if errors:
        raise SettingsValidationError(errors)
    return result


def mask_secret(value: Any) -> str:
    text = str(value or "")
    if not text:
        return ""
    if len(text) >= 8:
        return "…" + text[-4:]
    return "…"


def _clean_overrides(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    return {key: value for key, value in raw.items() if key in EDITABLE_FIELDS}


def build_effective(base: Settings, overrides: dict[str, Any]) -> Settings:
    """合并 base + 覆盖值，返回经 pydantic 校验的新 Settings；非法覆盖值自动丢弃。"""
    clean = _clean_overrides(overrides)
    for _ in range(len(clean) + 1):
        data = base.model_dump()
        data.update(clean)
        try:
            return Settings(**data)
        except ValidationError:
            valid = validate_base_fields(clean)
            if valid == clean:
                break
            clean = valid
    return base.model_copy()


def validate_base_fields(clean: dict[str, Any]) -> dict[str, Any]:
    """逐字段剔除非法覆盖值（用于容错旧数据/手工改库）。"""
    values_raw = {k: v for k, v in clean.items() if k in VALUE_FIELDS}
    secrets_raw = {k: v for k, v in clean.items() if k in SECRET_FIELDS}
    kept: dict[str, Any] = {}
    for field, value in values_raw.items():
        try:
            kept.update(validate_values_patch({field: value}))
        except SettingsValidationError:
            continue
    for field, value in secrets_raw.items():
        if isinstance(value, str) and value.strip():
            kept[field] = value.strip()
    return kept


def apply_to_current(current: Settings, effective: Settings) -> None:
    """就地更新共享的 Settings 对象（app.state / worker / scheduler 持有同一引用）。"""
    for field in Settings.model_fields:
        setattr(current, field, getattr(effective, field))


def load_overrides(session: Session) -> dict[str, Any]:
    row = session.get(AppSetting, SETTINGS_ROW_ID)
    if row is None:
        return {}
    return _clean_overrides(row.values or {})


def save_overrides(session: Session, overrides: dict[str, Any]) -> None:
    row = session.get(AppSetting, SETTINGS_ROW_ID)
    if row is None:
        row = AppSetting(id=SETTINGS_ROW_ID, values={})
        session.add(row)
    row.values = dict(overrides)
    row.updated_at = datetime.now(UTC)
    session.commit()


def apply_persisted_overrides(session_factory: Any, settings: Settings) -> dict[str, Any]:
    """启动时把 DB 覆盖值应用到 settings（就地）；返回加载到的覆盖值。"""
    try:
        with session_factory() as session:
            overrides = load_overrides(session)
    except Exception:  # noqa: BLE001 - 表未迁移等场景不能阻塞启动
        return {}
    if overrides:
        try:
            apply_to_current(settings, build_effective(settings, overrides))
        except Exception:  # noqa: BLE001
            return {}
    return overrides


def parse_source_order(settings: Settings) -> list[str]:
    raw = getattr(settings, "search_source_order", "") or ""
    return [name.strip() for name in raw.split(",") if name.strip()]


def providers_view(settings: Settings) -> list[dict[str, Any]]:
    from signallens.providers.registry import REGISTRY
    from signallens.providers.source_policy import DEFAULT_POLICIES, SourcePolicyRegistry

    policies = SourcePolicyRegistry()
    order = parse_source_order(settings)
    rows: list[dict[str, Any]] = []
    for name in [n for n in REGISTRY if n != "company_site"]:
        provider = REGISTRY[name]
        policy = DEFAULT_POLICIES.get(name)
        key_field = getattr(policy, "key_field", "") if policy else getattr(provider, "key_field", "")
        requires_key = bool(getattr(policy, "requires_key", getattr(provider, "requires_key", False)))
        terms_status = getattr(policy, "terms_status", getattr(provider, "terms_status", "unreviewed"))
        terms_url = getattr(policy, "terms_url", getattr(provider, "terms_url", ""))
        tier = getattr(policy, "tier", getattr(provider, "tier", "optional"))
        if name in policies.policies:
            allowed = policies.allowed(name, settings)
            deny_reason = "" if allowed else policies.deny_reason(name, settings)
        else:
            allowed = (not requires_key) or bool(key_field and getattr(settings, key_field, ""))
            deny_reason = "" if allowed else "未配置 API key"
        rows.append({
            "name": name,
            "tier": tier,
            "terms_status": terms_status,
            "terms_url": terms_url,
            "requires_key": requires_key,
            "key_field": key_field,
            "key_configured": bool(key_field and getattr(settings, key_field, "")),
            "allowed": allowed,
            "deny_reason": deny_reason,
            "in_order": name in order,
        })
    return rows


def public_view(base: Settings, current: Settings, overrides: dict[str, Any]) -> dict[str, Any]:
    values = {field: getattr(current, field) for field in VALUE_FIELDS}
    secrets = {
        field: {"configured": bool(getattr(current, field, "")), "hint": mask_secret(getattr(current, field, ""))}
        for field in SECRET_FIELDS
    }
    readonly = {
        "app_env": current.app_env,
        "app_host": current.app_host,
        "app_port": current.app_port,
        "data_dir": str(current.data_dir),
        "database_url": current.database_url,
        "log_level": current.log_level,
        "static_dir": str(current.static_dir),
        "start_background_workers": bool(current.start_background_workers),
    }
    return {
        "version": 1,
        "values": values,
        "secrets": secrets,
        "readonly": readonly,
        "providers": providers_view(current),
        "overridden": sorted(overrides.keys()),
        "sections": SECTION_FIELDS,
    }


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    values: dict[str, Any] = Field(default_factory=dict)
    secrets: dict[str, Any] = Field(default_factory=dict)


def reset_overrides(overrides: dict[str, Any], section: str) -> dict[str, Any]:
    if section == "all":
        return {}
    fields = set(SECTION_FIELDS.get(section, []))
    secrets = {k for k, sec in SECRET_SECTION.items() if sec == section}
    return {k: v for k, v in overrides.items() if k not in fields and k not in secrets}


class SettingsResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section: Literal["llm", "search", "sources", "network", "runtime", "webhook", "all"] = "all"


class SettingsTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["llm", "search"]
    provider: str = ""
