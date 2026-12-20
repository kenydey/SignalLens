"""CI 敏感字段扫描：密钥形状、非示例域邮箱、手机号；fixture 必须已脱敏。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXCLUDE_DIRS = {".git", "node_modules", ".venv", ".next", "out", "data", "__pycache__", "cache", "monitoring_cache", "monitoring_output", "VIANT Marketing Intelligence", "reference", ".venv312"}
ALLOW_FILES = {"apps/api/tests/providers/test_recorder_ccgp.py"}
KEY_PATTERNS = [
    (r"sk-[A-Za-z0-9]{16,}", "疑似 OpenAI 风格密钥"),
    (r"AIza[0-9A-Za-z_-]{20,}", "疑似 Google API 密钥"),
    (r"AKIA[0-9A-Z]{16}", "疑似 AWS Access Key"),
]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<![0-9])(\+?86[\s-]?)?1[3-9][0-9]{9}(?![0-9])")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    hits: list[str] = []
    for path in ROOT.rglob("*"):
        parts = set(path.parts)
        if any(part in EXCLUDE_DIRS for part in path.parts):
            continue
        if not path.is_file():
            continue
        if path.suffix == ".tsbuildinfo":
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel in ALLOW_FILES:
            continue
        if path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pattern, label in KEY_PATTERNS:
            if re.search(pattern, text):
                hits.append(f"{rel}: {label}")
        for match in EMAIL_RE.findall(text):
            domain = match.rsplit("@", 1)[-1].lower()
            if domain not in {"example.com", "example.org", "example.net"}:
                hits.append(f"{rel}: 非示例域邮箱 {match}")
        for match in PHONE_RE.findall(text):
            hits.append(f"{rel}: 疑似手机号 {match}")
    if hits:
        for line in hits:
            print("SECRET_SCAN:", line)
        return 1
    print("secret scan passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
