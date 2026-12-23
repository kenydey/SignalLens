"""设置中心：GET/PUT/reset/test、密钥掩码、持久化与热生效。"""
from __future__ import annotations

import httpx
import respx
from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.db import Base, build_engine
from signallens.main import create_app


def _make_settings(tmp_path, **kwargs) -> Settings:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "settings.db").as_posix(),
        data_dir=tmp_path, start_background_workers=False, **kwargs,
    )
    Base.metadata.create_all(build_engine(settings.database_url))
    return settings


def _token(client: TestClient) -> str:
    return client.get("/api/v1/bootstrap").json()["token"]


def test_get_settings_view_shape_and_no_secret_leak(tmp_path):
    with TestClient(create_app(_make_settings(tmp_path))) as client:
        resp = client.get("/api/v1/settings")
        assert resp.status_code == 200
        body = resp.json()
        assert body["values"]["llm_enabled"] == "off"
        assert body["values"]["deepseek_model"] == "deepseek-chat"
        assert "search_source_order" in body["values"]
        assert body["secrets"]["deepseek_api_key"] == {"configured": False, "hint": ""}
        names = [p["name"] for p in body["providers"]]
        assert {"cninfo", "tavily", "serper", "serpapi", "duckduckgo_html"} <= set(names)
        assert "company_site" not in names
        assert body["readonly"]["app_host"] == "127.0.0.1"
        assert "deepseek_api_key" not in resp.text or "sk-" not in resp.text


def test_put_settings_masks_secrets_and_applies_live(tmp_path):
    with TestClient(create_app(_make_settings(tmp_path))) as client:
        token = _token(client)
        headers = {"X-SignalLens-Token": token}
        secret = "sk-test-1234567890"
        payload = {
            "values": {
                "deepseek_model": "my-model", "llm_provider_order": "deepseek,ollama",
                "search_source_order": "tavily,cninfo,ccgp", "allow_unreviewed_tier1": True,
            },
            "secrets": {"deepseek_api_key": secret},
        }
        resp = client.put("/api/v1/settings", json=payload, headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert secret not in resp.text
        assert body["values"]["deepseek_model"] == "my-model"
        assert body["secrets"]["deepseek_api_key"] == {"configured": True, "hint": "…7890"}
        providers = {p["name"]: p for p in body["providers"]}
        assert providers["ccgp"]["allowed"] is True and providers["ccgp"]["in_order"] is True
        assert providers["duckduckgo_html"]["allowed"] is True and providers["duckduckgo_html"]["in_order"] is False
        assert providers["tavily"]["allowed"] is False and providers["tavily"]["in_order"] is True
        # 进程内热生效：app.state.settings 与 worker/scheduler 共享同一对象
        state = client.app.state
        assert state.settings.deepseek_model == "my-model"
        assert state.settings.deepseek_api_key == secret
        assert state.worker.settings.deepseek_model == "my-model"
        assert state.scheduler.settings.deepseek_model == "my-model"
        assert "deepseek_model" in body["overridden"]
        # GET 再读也不含明文
        again = client.get("/api/v1/settings")
        assert secret not in again.text and again.json()["values"]["deepseek_model"] == "my-model"


def test_put_settings_validation_errors(tmp_path):
    with TestClient(create_app(_make_settings(tmp_path))) as client:
        headers = {"X-SignalLens-Token": _token(client)}
        assert client.put("/api/v1/settings", json={"values": {"deepseek_model": "x"}}).status_code == 403
        bad_unknown = client.put("/api/v1/settings", json={"values": {"database_url": "sqlite:///evil.db"}}, headers=headers)
        assert bad_unknown.status_code == 422
        bad_range = client.put("/api/v1/settings", json={"values": {"search_max_queries_per_run": 999}}, headers=headers)
        assert bad_range.status_code == 422
        bad_llm_order = client.put("/api/v1/settings", json={"values": {"llm_provider_order": "openai"}}, headers=headers)
        assert bad_llm_order.status_code == 422
        bad_source = client.put("/api/v1/settings", json={"values": {"search_source_order": "company_site"}}, headers=headers)
        assert bad_source.status_code == 422
        bad_secret = client.put("/api/v1/settings", json={"secrets": {"deepseek_api_key": ""}}, headers=headers)
        assert bad_secret.status_code == 422
        bad_null = client.put("/api/v1/settings", json={"values": {"deepseek_model": None}}, headers=headers)
        assert bad_null.status_code == 422
        bad_url = client.put("/api/v1/settings", json={"values": {"deepseek_base_url": "ftp://x"}}, headers=headers)
        assert bad_url.status_code == 422
        # 失败后没有部分写入
        view = client.get("/api/v1/settings").json()
        assert view["overridden"] == []


def test_settings_persist_across_restart_and_reset(tmp_path):
    settings1 = _make_settings(tmp_path)
    with TestClient(create_app(settings1)) as client:
        headers = {"X-SignalLens-Token": _token(client)}
        resp = client.put("/api/v1/settings", json={
            "values": {"export_max_rows": 1234, "deepseek_model": "persist-me"},
            "secrets": {"deepseek_api_key": "sk-persist-key-0001", "tavily_api_key": "tv-12345678"},
        }, headers=headers)
        assert resp.status_code == 200, resp.text
    # 新 app + 新 Settings 对象：启动时从 DB 覆盖值恢复
    settings2 = _make_settings(tmp_path)
    with TestClient(create_app(settings2)) as client:
        body = client.get("/api/v1/settings").json()
        assert body["values"]["export_max_rows"] == 1234
        assert body["values"]["deepseek_model"] == "persist-me"
        assert body["secrets"]["deepseek_api_key"]["configured"] is True
        assert body["secrets"]["tavily_api_key"]["configured"] is True
        assert client.app.state.settings.deepseek_model == "persist-me"
        headers = {"X-SignalLens-Token": _token(client)}
        # 只清除一个密钥（null）
        resp = client.put("/api/v1/settings", json={"secrets": {"deepseek_api_key": None}}, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["secrets"]["deepseek_api_key"]["configured"] is False
        assert resp.json()["secrets"]["tavily_api_key"]["configured"] is True
        # reset 某分组
        resp = client.post("/api/v1/settings/reset", json={"section": "llm"}, headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["values"]["deepseek_model"] == "deepseek-chat"
        assert "tavily_api_key" in body["overridden"]  # 其他分组保留
        assert body["values"]["export_max_rows"] == 1234
        resp = client.post("/api/v1/settings/reset", json={"section": "all"}, headers=headers)
        assert resp.json()["overridden"] == []
        assert resp.json()["values"]["export_max_rows"] == 10000
        assert resp.json()["secrets"]["tavily_api_key"]["configured"] is False


def test_settings_test_endpoint_llm(tmp_path):
    settings = _make_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        headers = {"X-SignalLens-Token": _token(client)}
        out = client.post("/api/v1/settings/test", json={"kind": "llm", "provider": "deepseek"}, headers=headers)
        assert out.status_code == 200
        assert out.json()["ok"] is False and "API key" in out.json()["detail"]
        # 配置 key + mock deepseek 成功
        client.put("/api/v1/settings", json={"secrets": {"deepseek_api_key": "sk-abcdefgh-9999"}}, headers=headers)
        with respx.mock:
            respx.post("https://api.deepseek.com/chat/completions").mock(
                return_value=httpx.Response(200, json={"choices": [{"message": {"content": "pong"}}]})
            )
            ok = client.post("/api/v1/settings/test", json={"kind": "llm", "provider": "deepseek"}, headers=headers)
        assert ok.status_code == 200 and ok.json()["ok"] is True
        assert "HTTP 200" in ok.json()["detail"]
        assert "sk-abcdefgh-9999" not in ok.text
        # search provider 未配置 key → 明确不可用
        denied = client.post("/api/v1/settings/test", json={"kind": "search", "provider": "tavily"}, headers=headers)
        assert denied.json()["ok"] is False and "不可用" in denied.json()["detail"]
        unknown = client.post("/api/v1/settings/test", json={"kind": "search", "provider": "company_site"}, headers=headers)
        assert unknown.json()["ok"] is False


def test_old_database_without_app_settings_table_is_upgraded_on_start(tmp_path):
    """旧库（只差 app_settings 表）：create_app 自动补表，GET /settings 可用。"""
    from sqlalchemy import text

    settings = _make_settings(tmp_path)
    with build_engine(settings.database_url).begin() as conn:
        conn.execute(text("DROP TABLE app_settings"))
    settings2 = _make_settings(tmp_path)
    with TestClient(create_app(settings2)) as client:
        resp = client.get("/api/v1/settings")
        assert resp.status_code == 200
        assert "values" in resp.json()
        headers = {"X-SignalLens-Token": _token(client)}
        put = client.put("/api/v1/settings", json={"values": {"deepseek_model": "old-db-ok"}}, headers=headers)
        assert put.status_code == 200
