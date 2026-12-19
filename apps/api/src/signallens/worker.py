"""本地单后台 worker：SQLite 原子领取 + 租约/心跳 + 60 分钟硬截止。"""
from __future__ import annotations

import threading
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select

from signallens.db import build_engine, build_session_factory
from signallens.models import SearchRun
from signallens.pipeline import execute_run

LEASE_SECONDS = 120


class LocalWorker:
    """单进程单 worker；停止标记在安全边界生效。"""

    def __init__(self, settings: Any):
        self.settings = settings
        self.engine = build_engine(settings.database_url)
        self.factory = build_session_factory(self.engine)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._heartbeat_thread: threading.Thread | None = None
        self.current_run_id: int | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="signal-lens-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def join(self, timeout: float | None = None) -> None:
        if self._thread:
            self._thread.join(timeout)

    def _claim(self) -> int | None:
        with self.factory() as session, session.begin():
                row = session.scalar(
                    select(SearchRun).where(SearchRun.status == "queued").order_by(SearchRun.id).limit(1)
                )
                if row is None:
                    return None
                now = datetime.now(UTC)
                row.status = "running"
                row.lease_until = now + timedelta(seconds=LEASE_SECONDS)
                row.worker_heartbeat_at = now
                row.attempt += 1
                return row.id
        return None

    def _heartbeat_loop(self) -> None:
        while not self._stop.is_set():
            time.sleep(10)
            run_id = self.current_run_id
            if run_id is None:
                continue
            with self.factory() as session:
                run = session.get(SearchRun, run_id)
                if run and run.status == "running":
                    now = datetime.now(UTC)
                    run.worker_heartbeat_at = now
                    run.lease_until = now + timedelta(seconds=LEASE_SECONDS)
                    session.commit()

    def _loop(self) -> None:
        self._heartbeat_thread = threading.Thread(
            target=self._heartbeat_loop, name="signal-lens-heartbeat", daemon=True
        )
        self._heartbeat_thread.start()
        while not self._stop.is_set():
            run_id = self._claim()
            if run_id is None:
                time.sleep(1)
                continue
            self.current_run_id = run_id
            try:
                execute_run(self.settings, run_id)
            finally:
                self.current_run_id = None
                with self.factory() as session:
                    session.query(SearchRun).filter(SearchRun.id == run_id).update(
                        {"lease_until": None, "worker_heartbeat_at": None}
                    )
                    session.commit()

    def recover_expired_leases(self) -> int:
        """启动时把过期 running run 放回 queued（幂等 stage 防重复副作用）。"""
        with self.factory() as session:
            now = datetime.now(UTC)
            rows = session.query(SearchRun).filter(
                SearchRun.status == "running",
                SearchRun.lease_until.is_not(None),
                SearchRun.lease_until < now,
            ).all()
            for row in rows:
                if row.attempt < 3:
                    row.status = "queued"
                else:
                    row.status = "failed"
                    row.error_code = "lease_expired"
            session.commit()
            return len(rows)