"""共享 HTTP 客户端：超时、重试、限速、缓存与 SSRF 防护。"""
from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import socket
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from signallens.providers.base import ProviderError

PRIVATE_NETS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)

RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


def _hash_params(params: dict) -> str:
    """参数指纹用于缓存键；日志与缓存键绝不包含密钥原文。"""
    payload = json.dumps(params, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


def host_is_private(host: str) -> bool:
    """解析主机名并检查是否落在私网/环回地址（DNS 不通过则拒绝）。"""
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    if not infos:
        return True
    for info in infos:
        addr = ipaddress.ip_address(info[4][0])
        if any(addr in net for net in PRIVATE_NETS):
            return True
    return False


def validate_url(url: str) -> str:
    """仅允许 http(s) 且非私网主机；返回规范化 URL。"""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ProviderError("http", f"非 http(s) 协议被拒绝: {parsed.scheme}", code="ssrf_blocked")
    if not parsed.hostname:
        raise ProviderError("http", "缺少主机名", code="ssrf_blocked")
    if host_is_private(parsed.hostname):
        raise ProviderError("http", f"私网/环回主机被拒绝: {parsed.hostname}", code="ssrf_blocked")
    return url


class HttpFetcher:
    """带重试/限速/缓存/SSRF 的共享抓取器。"""

    def __init__(self, provider: str, *, min_interval: float = 0.5, max_retries: int = 2,
                 cache_dir: Path | None = None, cache_ttl: int = 3600, robots_policy: str = "deny"):
        self.provider = provider
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.cache_dir = cache_dir
        self.cache_ttl = cache_ttl
        self.robots_policy = robots_policy
        self._last_request = 0.0
        self._lock = asyncio.Lock()
        self._client = httpx.AsyncClient(timeout=15.0, follow_redirects=False)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _respect_rate_limit(self) -> None:
        async with self._lock:
            wait = self.min_interval - (time.monotonic() - self._last_request)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request = time.monotonic()

    def _cache_path(self, key: str) -> Path | None:
        if self.cache_dir is None:
            return None
        return self.cache_dir / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json")

    def _cache_get(self, key: str) -> dict | None:
        path = self._cache_path(key)
        if path is None or not path.exists():
            return None
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if time.time() - entry.get("stored_at", 0) > self.cache_ttl:
            return None
        return entry.get("value")

    def _cache_put(self, key: str, value: dict) -> None:
        path = self._cache_path(key)
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"stored_at": time.time(), "value": value}, ensure_ascii=False, default=str),
            encoding="utf-8",
        )

    async def request_text(
        self, method: str, url: str, *, params: dict | None = None,
        json_body: dict | None = None, headers: dict | None = None,
        cache_key: str | None = None,
    ) -> str:
        """请求并返回文本；命中缓存时零网络调用。"""
        validate_url(url)
        params = params or {}
        cache_key = cache_key or f"text:{method}:{url}:{_hash_params(params)}:{_hash_params(json_body or {})}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return str(cached)
        await self._respect_rate_limit()
        attempt = 0
        while True:
            try:
                response = await self._client.request(
                    method, url, params=params, json=json_body, headers=headers or {},
                )
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        raise ProviderError(self.provider, "重定向缺少 location", code="bad_redirect")
                    url = urljoin(url, location)
                    validate_url(url)
                    attempt += 1
                    if attempt > 5:
                        raise ProviderError(self.provider, "重定向次数超限", code="too_many_redirects")
                    continue
                if response.status_code in RETRYABLE_STATUS and attempt < self.max_retries:
                    retry_after = response.headers.get("retry-after")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
                    await asyncio.sleep(min(delay, 30))
                    attempt += 1
                    continue
                if response.status_code == 401 or response.status_code == 403:
                    raise ProviderError(self.provider, f"配置错误 HTTP {response.status_code}", code="auth_error")
                if response.status_code >= 400:
                    raise ProviderError(self.provider, f"HTTP {response.status_code}", code="http_error")
                value = response.text
                self._cache_put(cache_key, value)
                return value
            except (httpx.TimeoutException, httpx.NetworkError, httpx.ProtocolError) as exc:
                if attempt < self.max_retries:
                    attempt += 1
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise ProviderError(self.provider, f"网络错误: {exc}", retryable=True, code="network_error") from exc

    async def request_json(
        self, method: str, url: str, *, params: dict | None = None,
        json_body: dict | None = None, headers: dict | None = None,
        cache_key: str | None = None,
    ) -> dict:
        """请求并解析 JSON；命中缓存时零网络调用。"""
        validate_url(url)
        params = params or {}
        cache_key = cache_key or f"json:{method}:{url}:{_hash_params(params)}:{_hash_params(json_body or {})}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached
        await self._respect_rate_limit()
        attempt = 0
        while True:
            try:
                response = await self._client.request(
                    method, url, params=params, json=json_body, headers=headers or {},
                )
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        raise ProviderError(self.provider, "重定向缺少 location", code="bad_redirect")
                    url = urljoin(url, location)
                    validate_url(url)
                    attempt += 1
                    if attempt > 5:
                        raise ProviderError(self.provider, "重定向次数超限", code="too_many_redirects")
                    continue
                if response.status_code in RETRYABLE_STATUS and attempt < self.max_retries:
                    retry_after = response.headers.get("retry-after")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
                    await asyncio.sleep(min(delay, 30))
                    attempt += 1
                    continue
                if response.status_code == 401 or response.status_code == 403:
                    raise ProviderError(self.provider, f"配置错误 HTTP {response.status_code}", code="auth_error")
                if response.status_code >= 400:
                    raise ProviderError(self.provider, f"HTTP {response.status_code}", code="http_error")
                value = response.json()
                self._cache_put(cache_key, value)
                return value
            except (httpx.TimeoutException, httpx.NetworkError, httpx.ProtocolError) as exc:
                if attempt < self.max_retries:
                    attempt += 1
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise ProviderError(self.provider, f"网络错误: {exc}", retryable=True, code="network_error") from exc