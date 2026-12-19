"""RunEvent 追加写：seq 与状态变更同一事务原子分配。"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from signallens.models import RunEvent

EVENT_STAGE_CHANGED = "stage_changed"
EVENT_PROGRESS = "progress"
EVENT_PROVIDER_WARNING = "provider_warning"
EVENT_COMPLETED = "completed"
EVENT_FAILED = "failed"


def append_event(
    session: Session, run_id: int, event_type: str, payload: dict, *, flush: bool = True
) -> RunEvent:
    """同一事务内 seq = MAX(seq)+1（单写者队列保证原子性，见 2.15）。"""
    current = session.scalar(select(func.max(RunEvent.seq)).where(RunEvent.run_id == run_id))
    seq = (current or 0) + 1
    event = RunEvent(run_id=run_id, seq=seq, event_type=event_type, payload=payload)
    session.add(event)
    if flush:
        session.flush()
    return event
