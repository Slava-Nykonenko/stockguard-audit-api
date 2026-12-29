from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.db import get_db
from app.models.inventory import ReconciliationRun
from app.schemas.inventory import (
    ReconciliationRunCreateSchema,
    ReconciliationRunViewSchema,
)
from app.services.three_way_match import run_three_way_match as execute_three_way_match

router = APIRouter(prefix="/reconciliations", tags=["Reconciliations"])


@router.post(
    "/run",
    response_model=ReconciliationRunViewSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_reconciliation_run(
    params: ReconciliationRunCreateSchema,
    db: AsyncSession = Depends(get_db),
) -> ReconciliationRunViewSchema:
    run = ReconciliationRun(
        period_start=params.period_start,
        period_end=params.period_end,
        tolerance_pct=params.tolerance_pct,
        total_skus_checked=0,
        anomalies_found=0,
    )

    try:
        db.add(run)
        await db.flush()
        await execute_three_way_match(
            db=db,
            run=run,
            period_start=params.period_start,
            period_end=params.period_end,
            tolerance_pct=params.tolerance_pct,
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except SQLAlchemyError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"An error occurred while running reconciliation: {exc}",
        ) from exc

    stmt = (
        select(ReconciliationRun)
        .where(ReconciliationRun.id == run.id)
        .options(selectinload(ReconciliationRun.anomalies))
    )
    loaded_run = (await db.execute(stmt)).scalar_one()
    return ReconciliationRunViewSchema.model_validate(loaded_run)
