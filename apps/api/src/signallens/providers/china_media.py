"""中文财经/行业媒体 allowlist（Tier-1）：逐条人工审核后才启用。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from signallens.providers.base import Provider, ProviderWarning, RunContext, SearchHit


class ChinaMediaProvider(Provider):
    name = "china_media"
    tier = "tier1"
    terms_status = "unreviewed"

    ALLOWLIST_FILE = Path(__file__).resolve().parents[3] / "data" / "media_allowlist.json"

    def load_entries(self) -> list[dict[str, str]]:
        if not self.ALLOWLIST_FILE.exists():
            return []
        return json.loads(self.ALLOWLIST_FILE.read_text(encoding="utf-8")).get("entries", [])

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        entries = [e for e in self.load_entries() if e.get("terms_status") == "approved"]
        if not entries:
            raise ProviderWarning(self.name, "allowlist 为空或没有已审核条目")
        raise ProviderWarning(self.name, "抓取实现待逐站接入（阶段 3 后续）")