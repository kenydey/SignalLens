"""API 路由骨架：阶段 2 只定义路径与状态码，阶段 6 接入实现。"""
from fastapi import APIRouter, HTTPException

router = APIRouter()


def _not_implemented() -> HTTPException:
    return HTTPException(status_code=501, detail="阶段 6 接入实现")


@router.post("/runs")
async def create_run():
    raise _not_implemented()


@router.get("/runs/{run_id}")
async def get_run(run_id: int):
    raise _not_implemented()


@router.get("/runs/{run_id}/events")
async def stream_events(run_id: int):
    raise _not_implemented()


@router.get("/schedules")
async def list_schedules():
    raise _not_implemented()


@router.post("/schedules")
async def create_schedule():
    raise _not_implemented()


@router.patch("/schedules/{schedule_id}")
async def update_schedule(schedule_id: int):
    raise _not_implemented()


@router.delete("/schedules/{schedule_id}")
async def delete_schedule(schedule_id: int):
    raise _not_implemented()


@router.get("/opportunities")
async def list_opportunities():
    raise _not_implemented()


@router.get("/opportunities/detail")
async def opportunity_detail(id: int):
    raise _not_implemented()


@router.get("/companies/{company_id}/timeline")
async def company_timeline(company_id: int):
    raise _not_implemented()


@router.post("/feedback")
async def create_feedback():
    raise _not_implemented()


@router.get("/suppressions")
async def list_suppressions():
    raise _not_implemented()


@router.post("/suppressions")
async def create_suppression():
    raise _not_implemented()


@router.get("/opportunities.csv")
async def export_csv():
    raise _not_implemented()


@router.get("/opportunities.xlsx")
async def export_xlsx():
    raise _not_implemented()


@router.get("/runs/{run_id}/compliance-pack")
async def compliance_pack(run_id: int):
    raise _not_implemented()
