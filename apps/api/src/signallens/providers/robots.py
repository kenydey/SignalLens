"""robots.txt 策略（保守默认；条款未明不默认启用）。"""
from __future__ import annotations

from urllib.parse import urlparse


def parse_robots_rules(body: str, user_agent: str = "*") -> tuple[list[str], list[str]]:
    """解析 robots.txt 的 allow/disallow 规则（返回原始模式列表）。"""
    allow: list[str] = []
    disallow: list[str] = []
    current_agent = "*"
    for raw in body.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        lowered = line.lower()
        if lowered.startswith("user-agent:"):
            current_agent = line.split(":", 1)[1].strip().lower()
            continue
        if current_agent not in ("*", user_agent.lower()):
            continue
        if lowered.startswith("disallow:"):
            disallow.append(line.split(":", 1)[1].strip())
        elif lowered.startswith("allow:"):
            allow.append(line.split(":", 1)[1].strip())
    return allow, disallow


def is_path_allowed(path: str, allow: list[str], disallow: list[str]) -> bool:
    """最长前缀匹配：disallow 命中且无更长 allow 时拒绝。"""
    match_len = -1
    decision = True
    for rule in disallow:
        if rule and path.startswith(rule) and len(rule) > match_len:
            match_len = len(rule)
            decision = False
    for rule in allow:
        if rule and path.startswith(rule) and len(rule) > match_len:
            match_len = len(rule)
            decision = True
    return decision


def robots_key(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}/robots.txt"
