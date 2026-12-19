"""Alembic 迁移 smoke：upgrade → downgrade → upgrade。"""
import os
import subprocess
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]


def _alembic(db_url: str, args: list[str]) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["DATABASE_URL"] = db_url
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=API_DIR, env=env, capture_output=True, text=True, timeout=120, check=False,
    )


def test_upgrade_downgrade_upgrade(tmp_path):
    db_path = (tmp_path / "mig.db").as_posix()
    db_url = f"sqlite:///{db_path}"
    up = _alembic(db_url, ["upgrade", "head"])
    assert up.returncode == 0, up.stderr
    down = _alembic(db_url, ["downgrade", "base"])
    assert down.returncode == 0, down.stderr
    up2 = _alembic(db_url, ["upgrade", "head"])
    assert up2.returncode == 0, up2.stderr