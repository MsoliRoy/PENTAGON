from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.engineering.schemas import EngineeringMetricsRead
from pentagon.engineering.service import get_engineering_metrics
from pentagon.identity.dependencies import require_permission

router = APIRouter(tags=["engineering intelligence"])


@router.get("/engineering/metrics", response_model=EngineeringMetricsRead)
async def read_engineering_metrics(
    days: int = Query(default=30, ge=7, le=90),
    context: RequestContext = Depends(require_permission("agent.run.read")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    if days not in {7, 30, 90}:
        raise HTTPException(
            status_code=422,
            detail="The reporting window must be 7, 30 or 90 days.",
        )
    result = await get_engineering_metrics(
        session,
        context.organisation_id,
        context.workspace_id,
        days=days,
    )
    await session.commit()
    return result
