"""本地 worker 领取/恢复与调度 tick 幂等测试。"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from signallens.config import Settings
from signallens.db import Base, build_engine, build_session_factory
from signallens.models import ICPProfile, SearchRun, SearchSchedule
from signallens.scheduler import LocalScheduler
from signallens.worker import LocalWorker


def _setup(tmp_path) -> tuple[Settings, object]:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "w.db").as_posix(),
        data_dir=tmp_path, start_background_workers=False,
    )
    engine = build_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = build_session_factory(engine)
    return settings, factory


def test_worker_claim_and_recover(tmp_path):
    settings, factory = _setup(tmp_path)
    with factory() as session:
        profile = ICPProfile(name="p", keywords=["k"])
        session.add(profile)
        session.flush()
        session.add(SearchRun(icp_profile_id=profile.id, mode="fixture", status="queued"))
        session.commit()
    worker = LocalWorker(settings)
    run_id = worker._claim()
    assert run_id is not None
    with factory() as session:
        run = session.get(SearchRun, run_id)
        assert run.status == "running"
        run.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    recovered = worker.recover_expired_leases()
    assert recovered == 1
    with factory() as session:
        run = session.get(SearchRun, run_id)
        assert run.status == "queued"


def test_scheduler_tick_idempotent(tmp_path):
    settings, factory = _setup(tmp_path)
    with factory() as session:
        profile = ICPProfile(name="p", keywords=["k"], seed_domains=["example.com"])
        session.add(profile)
        session.flush()
        due = datetime.now(UTC) - timedelta(minutes=5)
        session.add(
            SearchSchedule(
                icp_profile_id=profile.id, name="s", cron="0 9 * * *",
                timezone="Asia/Shanghai", mode="fixture", enabled=True, next_run_at=due,
            )
        )
        session.commit()
    scheduler = LocalScheduler(settings)
    assert scheduler._tick() == 1
    with factory() as session:
        runs = session.scalars(select(SearchRun)).all()
        assert len(runs) == 1
        assert runs[0].run_kind == "enrichment"
        assert runs[0].schedule_id is not None
        schedule = session.scalars(select(SearchSchedule)).all()[0]
        assert schedule.next_run_at > datetime.now(UTC).replace(tzinfo=None)
    assert scheduler._tick() == 0  # 尚未到期，不重复创建