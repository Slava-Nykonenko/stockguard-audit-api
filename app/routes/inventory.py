from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.inventory import (
    AnomalyFilterParams,
    AnomalyListViewSchema,
    AnomalyViewSchema,
    GoodReceivedRetrieveSchema,
    GoodsDispatchRetrieveSchema,
    GoodsDispatchSchema,
    GoodsReceivedSchema,
    SkuCreateSchema,
    SkuFilterParams,
    SkuListItemSchema,
    SkuListViewSchema,
    SkuLocationFilterParams,
    SkuLocationListSchema,
    SkuLocationViewSchema,
    SkuUpdateSchema,
    StockMovementAdjustmentRetrieveSchema,
    StockMovementAdjustmentSchema,
    StockMovementTransferRetrieveSchema,
    StockMovementTransferSchema,
)
from app.services.inventory import (
    adjust_stock_service,
    anomaly_retrieve_service,
    get_anomalies_list,
    get_sku_by_id,
    get_sku_location_by_id,
    get_sku_locations_list,
    get_skus_list,
    goods_dispatch_service,
    goods_received_service,
    sku_create_service,
    sku_delete_service,
    sku_update_service,
    transfer_stock_service,
)


router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/skus", response_model=SkuListViewSchema)
async def get_skus(
    request: Request,
    db: AsyncSession = Depends(get_db),
    params: SkuFilterParams = Depends(),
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
        sort_by=params.sort_by,
    )


@router.post("/skus", response_model=SkuListItemSchema, status_code=201)
async def create_sku(sku_data: SkuCreateSchema, db: AsyncSession = Depends(get_db)):
    """
    Create a new SKU in the inventory.
    """
    return await sku_create_service(sku_data=sku_data.model_dump(), db=db)


@router.patch("/skus/{id}", response_model=SkuListItemSchema)
async def update_sku(
    id: int, sku_data: SkuUpdateSchema, db: AsyncSession = Depends(get_db)
):
    """
    Update an existing SKU in the inventory.
    """
    return await sku_update_service(
        db=db, id=id, sku_data=sku_data.model_dump(exclude_unset=True)
    )


@router.delete("/skus/{id}", status_code=204)
async def delete_sku(id: int, db: AsyncSession = Depends(get_db)):
    """
    Delete an existing SKU from the inventory.
    """
    return await sku_delete_service(db=db, id=id)


@router.get("/skus/{id}", response_model=SkuListItemSchema)
async def get_sku(id: int, db: AsyncSession = Depends(get_db)):
    """
    Retrieve a specific SKU by its ID.
    """
    return await get_sku_by_id(db=db, id=id)


@router.get("/sku_locations", response_model=SkuLocationListSchema)
async def get_sku_locations(
    request: Request,
    db: AsyncSession = Depends(get_db),
    params: SkuLocationFilterParams = Depends(),
):
    """
    Retrieve a list of all SKU locations in the inventory.
    """
    filters = params.model_dump(exclude={"page", "per_page"}, exclude_none=True)
    return await get_sku_locations_list(
        request=request,
        db=db,
        filters=filters,
        page=params.page,
        per_page=params.per_page,
    )


@router.get("/sku_locations/{id}", response_model=SkuLocationViewSchema)
async def get_sku_location(id: int, db: AsyncSession = Depends(get_db)):
    """
    Retrieve a specific SKU location by its ID.
    """
    return await get_sku_location_by_id(db=db, id=id)


@router.post("/goods_received", response_model=GoodReceivedRetrieveSchema)
async def goods_received(
    payload: GoodsReceivedSchema, db: AsyncSession = Depends(get_db)
):
    return await goods_received_service(db=db, product_data=payload.model_dump())


@router.get("/anomalies", response_model=AnomalyListViewSchema)
async def get_anomalies(
    request: Request,
    db: AsyncSession = Depends(get_db),
    params: AnomalyFilterParams = Depends(),
):
    """
    Retrieve a list of Anomalies in the inventory.
    """
    filters = params.model_dump(
        exclude={"page", "per_page", "sort_by"}, exclude_none=True
    )
    return await get_anomalies_list(
        request=request,
        db=db,
        filters=filters,
        page=params.page,
        per_page=params.per_page,
        sort_by=params.sort_by,
    )


@router.get("/anomalies/{id}", response_model=AnomalyViewSchema)
async def anomaly_retrieve(id: int, db: AsyncSession = Depends(get_db)):
    return await anomaly_retrieve_service(db=db, anomaly_id=id)


@router.post("/goods_dispatch", response_model=GoodsDispatchRetrieveSchema)
async def goods_dispatch(
    payload: GoodsDispatchSchema, db: AsyncSession = Depends(get_db)
):
    dispatching_data = payload.model_dump(exclude_none=True)
    return await goods_dispatch_service(db=db, dispatching_data=dispatching_data)


@router.post("/movements/transfer", response_model=StockMovementTransferRetrieveSchema)
async def transfer_stock(
    payload: StockMovementTransferSchema, db: AsyncSession = Depends(get_db)
):
    movement_data = payload.model_dump(exclude_none=True)
    return await transfer_stock_service(payload=movement_data, db=db)


@router.post("/movements/adjust", response_model=StockMovementAdjustmentRetrieveSchema)
async def stock_adjustment(
    payload: StockMovementAdjustmentSchema, db: AsyncSession = Depends(get_db)
):
    movement_data = payload.model_dump(exclude_none=True)
    return await adjust_stock_service(payload=movement_data, db=db)
