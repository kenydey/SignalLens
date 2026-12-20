"""LLM provider 路由（PROVIDER_MAP + ProviderHealth 冷却）测试。"""
import asyncio

import httpx
import pytest
import respx

from signallens.config import Settings
from signallens.llm import LlmRouter
from signallens.providers.base import ProviderError

OK_PAYLOAD = {"choices": [{"message": {"content": '{"ok": true}'}}]}
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
OLLAMA_URL = "http://127.0.0.1:11434/v1/chat/completions"


def _settings(tmp_path, **overrides) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path, **overrides)


def test_429_on_deepseek_falls_back_to_ollama_and_cools(tmp_path):
    settings = _settings(tmp_path, llm_provider_order="deepseek,ollama", deepseek_api_key="test-key")
    router = LlmRouter(settings)
    with respx.mock:
        respx.post(DEEPSEEK_URL).mock(return_value=httpx.Response(429))
        respx.post(OLLAMA_URL).mock(return_value=httpx.Response(200, json=OK_PAYLOAD))
        payload, provider = asyncio.run(router.complete("system", {}))
    assert provider == "ollama"
    assert payload == {"ok": True}
    assert router.health.is_cooling("deepseek") is True
    assert router.health.reason("deepseek") == "rate_limit"


def test_all_5xx_raises_all_providers_failed(tmp_path):
    settings = _settings(tmp_path, llm_provider_order="deepseek,ollama", deepseek_api_key="test-key")
    router = LlmRouter(settings)
    with respx.mock:
        respx.post(DEEPSEEK_URL).mock(return_value=httpx.Response(500))
        respx.post(OLLAMA_URL).mock(return_value=httpx.Response(503))
        with pytest.raises(ProviderError) as exc:
            asyncio.run(router.complete("system", {}))
    assert exc.value.code == "all_providers_failed"
    assert router.health.is_cooling("deepseek") is True
    assert router.health.is_cooling("ollama") is True


def test_other_4xx_marks_short_cooldown_and_continues(tmp_path):
    settings = _settings(tmp_path, llm_provider_order="deepseek,ollama", deepseek_api_key="test-key")
    router = LlmRouter(settings)
    with respx.mock:
        respx.post(DEEPSEEK_URL).mock(return_value=httpx.Response(401))
        respx.post(OLLAMA_URL).mock(return_value=httpx.Response(200, json=OK_PAYLOAD))
        payload, provider = asyncio.run(router.complete("system", {}))
    assert provider == "ollama"
    assert payload == {"ok": True}
    assert router.health.reason("deepseek") == "error"


def test_network_error_marks_cooldown_and_continues(tmp_path):
    settings = _settings(tmp_path, llm_provider_order="deepseek,ollama", deepseek_api_key="test-key")
    router = LlmRouter(settings)
    with respx.mock:
        respx.post(DEEPSEEK_URL).mock(side_effect=httpx.ConnectError("connection refused"))
        respx.post(OLLAMA_URL).mock(return_value=httpx.Response(200, json=OK_PAYLOAD))
        _payload, provider = asyncio.run(router.complete("system", {}))
    assert provider == "ollama"
    assert router.health.reason("deepseek") == "error"


def test_no_key_and_no_ollama_raises_no_providers(tmp_path):
    settings = _settings(tmp_path, llm_provider_order="deepseek", deepseek_api_key="")
    router = LlmRouter(settings)
    with respx.mock, pytest.raises(ProviderError) as exc:
        asyncio.run(router.complete("system", {}))
    assert exc.value.code == "no_providers"


def test_success_resets_provider_health(tmp_path):
    settings = _settings(tmp_path, llm_provider_order="ollama")
    router = LlmRouter(settings)
    router.health.mark_error("ollama", 0.0)  # 过期冷却记录仍在状态里
    assert "ollama" in router.health.to_dict()
    with respx.mock:
        respx.post(OLLAMA_URL).mock(return_value=httpx.Response(200, json=OK_PAYLOAD))
        payload, provider = asyncio.run(router.complete("system", {}))
    assert provider == "ollama"
    assert payload == {"ok": True}
    assert router.health.to_dict() == {}
