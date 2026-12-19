"""本地会话 Token 与严格 Origin 校验。"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from fastapi import HTTPException, Request


@dataclass
class LocalAuth:
    token: str

    @classmethod
    def generate(cls) -> LocalAuth:
        return cls(token=secrets.token_urlsafe(32))

    def verify(self, request: Request, *, write: bool = False) -> None:
        """写操作/导出校验 token + 同源 Origin；跨站探测直接拒绝。"""
        if write:
            provided = request.headers.get("x-signallens-token", "")
            if not secrets.compare_digest(provided, self.token):
                raise HTTPException(status_code=403, detail="缺少或错误的本地会话 Token")
            origin = request.headers.get("origin", "")
            if origin and not origin.startswith("http://127.0.0.1") and not origin.startswith("http://localhost"):
                raise HTTPException(status_code=403, detail="Origin 不在本地环回白名单")
