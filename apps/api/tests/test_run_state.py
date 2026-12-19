"""运行状态机与 RunEvent 序号测试。"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from signallens.db import Base
from signallens.models import RunEvent
from signallens.run_state import InvalidTransition, next_seq, validate_transition


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_valid_transitions():
    assert validate_transition("queued", "running") is True
    assert validate_transition("running", "completed") is True
    assert validate_transition("running", "failed") is True
    assert validate_transition("running", "queued") is True  # 租约过期重入队
    assert validate_transition("queued", "failed") is True


def test_terminal_states_have_no_exit():
    assert validate_transition("completed", "running") is False
    assert validate_transition("failed", "running") is False


def test_unknown_state_rejected():
    with pytest.raises(InvalidTransition):
        validate_transition("nonsense", "running")


def test_next_seq_counts_up():
    session = make_session()
    assert next_seq(session, 1) == 1
    session.add(RunEvent(run_id=1, seq=1, event_type="stage_changed", payload={}))
    session.commit()
    assert next_seq(session, 1) == 2
    session.add(RunEvent(run_id=2, seq=1, event_type="progress", payload={}))
    session.commit()
    assert next_seq(session, 2) == 2


def test_seq_unique_constraint():
    session = make_session()
    session.add(RunEvent(run_id=1, seq=1, event_type="progress", payload={}))
    session.commit()
    session.add(RunEvent(run_id=1, seq=1, event_type="progress", payload={}))
    with pytest.raises(IntegrityError):
        session.commit()
