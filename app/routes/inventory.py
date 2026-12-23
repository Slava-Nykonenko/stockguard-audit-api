from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.inventory import SkuFilterParams, SkuListViewSchema
from app.services.inventory import get_skus_list


router = APIRouter(
    prefix="/inventory",
    tags=["inventory"]
    )

@router.get("/skus", response_model=SkuListViewSchema)
async def get_skus(
    request: Request,
    db: AsyncSession = Depends(get_db),
    params: SkuFilterParams = Depends()
):
    """
    Retrieve a list of all SKUs in the inventory.
    """
    filters = params.model_dump(
        exclude={"page", "per_page", "sort_by"}, exclude_none=True
    )
    return await get_skus_list(
        request=request,
        db=db,
        filters=filters,
        page=params.page,
        per_page=params.per_page,
        sort_by=params.sort_by
    )
