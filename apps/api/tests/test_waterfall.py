"""字段级瀑布与 ProviderAttempt 记录测试。"""
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from signallens.db import Base
from signallens.models import ProviderAttempt
from signallens.waterfall import waterfall


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_waterfall_early_stop_records_attempts():
    session = make_session()
    calls: list[str] = []

    def fetch(field: str) -> tuple[bool, dict]:
        calls.append(field)
        if field == "title":
            return True, {"tokens": {"in": 3, "out": 1}, "cost_estimate": 0.01}
        return False, {}

    steps = waterfall(
        session, 1, "llm:jd", ["title", "location", "department"], fetch,
        early_stop_after_success=True,
    )
    session.commit()
    assert calls == ["title"]
    assert steps[0].early_stop is True
    attempts = session.scalars(select(ProviderAttempt)).all()
    assert len(attempts) == 1
    assert attempts[0].early_stop_reason
    assert attempts[0].tokens == {"in": 3, "out": 1}
