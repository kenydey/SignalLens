"""内置调度 tick：到期计划创建 SearchRun，重叠跳过、漏跑只补一次。"""
from __future__ import annotations

import threading
from datetime import UTC, datetime
from typing import Any

from croniter import croniter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from signallens.db import build_engine, build_session_factory
from signallens.models import ICPProfile, SearchRun, SearchSchedule


class LocalScheduler:
    def __init__(self, settings: Any):
        self.settings = settings
        self.engine = build_engine(settings.database_url)
        self.factory = build_session_factory(self.engine)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._loop, name="signal-lens-scheduler", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _next_run_at(self, cron: str, base: datetime, tz: Any) -> datetime:
        from zoneinfo import ZoneInfo

        local = base.astimezone(ZoneInfo(tz))
        return croniter(cron, local).get_next(datetime).astimezone(UTC)

    def _tick(self) -> int:
        created = 0
        now = datetime.now(UTC)
        with self.factory() as session, session.begin():
                due = session.scalars(
                    select(SearchSchedule).where(
                        SearchSchedule.enabled.is_(True),
                        SearchSchedule.next_run_at.is_not(None),
                        SearchSchedule.next_run_at <= now,
                    )
                ).all()
                for schedule in due:
                    profile = session.get(ICPProfile, schedule.icp_profile_id)
                    if profile is None:
                        continue
                    overlap = session.scalar(
                        select(SearchRun).where(
                            SearchRun.schedule_id == schedule.id,
                            SearchRun.status.in_(["queued", "running"]),
                        )
                    )
                    if overlap is not None and schedule.overlap_policy == "skip":
                        scheduled_for = now
                    else:
                        scheduled_for = schedule.next_run_at
                    run = SearchRun(
                        icp_profile_id=schedule.icp_profile_id,
                        mode=schedule.mode, run_kind="enrichment" if profile.seed_domains else "discovery",
                        status="queued", stage="created",
                        schedule_id=schedule.id, scheduled_for=scheduled_for,
                    )
                    session.add(run)
                    session.flush()
                    schedule.last_run_id = run.id
                    if schedule.cron:
                        try:
                            schedule.next_run_at = self._next_run_at(schedule.cron, now, schedule.timezone)
                        except (ValueError, TypeError):
                            schedule.next_run_at = None
                    created += 1
        return created

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._tick()
            except IntegrityError:
                pass  # 唯一约束兜底：并发 tick 不重复创建
            except Exception as exc:  # noqa: BLE001
                import logging

                logging.getLogger("signallens.scheduler").warning("tick 错误：%s", exc)
            self._stop.wait(30)