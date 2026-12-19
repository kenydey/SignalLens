"""SearchRun 状态机与 RunEvent 序号分配。"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from signallens.enums import RunStatus
from signallens.models import RunEvent

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    RunStatus.queued.value: {RunStatus.running.value, RunStatus.failed.value},
    RunStatus.running.value: {RunStatus.completed.value, RunStatus.failed.value, RunStatus.queued.value},
    RunStatus.completed.value: set(),
    RunStatus.failed.value: set(),
}


class InvalidTransition(Exception):
    """状态跳转不在状态机允许集合内。"""


def validate_transition(current: str, next_status: str) -> bool:
    if current not in ALLOWED_TRANSITIONS:
        raise InvalidTransition(f"未知状态 {current}")
    return next_status in ALLOWED_TRANSITIONS[current]


def next_seq(session: Session, run_id: int) -> int:
    """计算 run 的下一个事件序号（须与写入处于同一事务，见 2.15）。"""
    current = session.scalar(
        select(func.max(RunEvent.seq)).where(RunEvent.run_id == run_id)
    )
    return (current or 0) + 1
