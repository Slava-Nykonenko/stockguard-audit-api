from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.inventory import SkuFilterParams, SkuListItemSchema, SkuListViewSchema, SkuLocationFilterParams, SkuLocationListSchema, SkuLocationViewSchema
from app.services.inventory import get_sku_by_id, get_sku_location_by_id, get_sku_locations_list, get_skus_list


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

    
@router.get("/skus/{id}", response_model=SkuListItemSchema)
async def get_sku(
    id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve a specific SKU by its ID.
    """
    return await get_sku_by_id(
        db=db,
        id=id
    )
        
@router.get("/sku_locations", response_model=SkuLocationListSchema)
async def get_sku_locations(
    request: Request,
    db: AsyncSession = Depends(get_db),
    params: SkuLocationFilterParams = Depends()
):
    """
    Retrieve a list of all SKU locations in the inventory.
    """
    filters = params.model_dump(
        exclude={"page", "per_page"}, exclude_none=True
    )
    return await get_sku_locations_list(
        request=request,
        db=db,
        filters=filters,
        page=params.page,
        per_page=params.per_page
    )

@router.get("/sku_locations/{id}", response_model=SkuLocationViewSchema)
async def get_sku_location(
    id: int,
    db: AsyncSession = Depends(get_db)
    ):
    """
    Retrieve a specific SKU location by its ID.
    """
    return await get_sku_location_by_id(
        db=db,
        id=id
    )
