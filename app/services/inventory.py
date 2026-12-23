from fastapi import HTTPException, Request, status
from sqlalchemy import asc, desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.inventory import SKU, SkuLocation
from app.schemas.inventory import SkuListItemSchema, SkuListViewSchema, SkuLocationListSchema, SkuLocationViewSchema
from app.utils.helpers import pagination_helper


async def get_skus_list(
    request: Request,
    db: AsyncSession,
    filters: dict,
    page: int,
    per_page: int,
    sort_by: str
):
    stmt = select(SKU)
    if filters.get("product_name"):
        stmt = stmt.where(SKU.product_name.ilike(f"%{filters['product_name']}%"))
    if filters.get("sku_code"):
        stmt = stmt.where(SKU.sku_code == filters["sku_code"])
    if sort_by == "alphabetical":
        stmt = stmt.order_by(asc(SKU.product_name))
    else:
        stmt = stmt.order_by(desc(SKU.created_at))

    result = await pagination_helper(
        request=request, db=db, stmt=stmt, page=page, per_page=per_page, load_options=[selectinload(SKU.locations)]
    )

    items_response = []
    for item in result["items"]:
        items_response.append(
            SkuListItemSchema(
                id=item.id,
                sku_code=item.sku_code,
                product_name=item.product_name,
                standard_unit_cost=item.standard_unit_cost,
                currency=item.currency,
                weight_kg=item.weight_kg,
                created_at=item.created_at,
                locations=item.locations,
            )
        )

    return SkuListViewSchema(
        items=items_response,
        total_items=result["total_items"],
        total_pages=result["total_pages"],
        prev_page=result["prev_page"],
        next_page=result["next_page"],
    )

async def get_sku_by_id(db: AsyncSession, id: int) -> SKU:
    stmt = select(SKU).where(SKU.id == id).options(selectinload(SKU.locations))
    result = await db.execute(stmt)
    result = result.scalar_one_or_none()
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU not found"
        )
    return result

async def sku_create_service(db: AsyncSession, sku_data: dict) -> SkuListItemSchema:
    new_sku = SKU(**sku_data)
    db.add(new_sku)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Conflicting data provided"
        )
    stmt = select(SKU).where(SKU.id == new_sku.id).options(selectinload(SKU.locations))
    result = await db.execute(stmt)
    new_sku = result.scalar_one_or_none()
    return SkuListItemSchema(
        id=new_sku.id,
        sku_code=new_sku.sku_code,
        product_name=new_sku.product_name,
        standard_unit_cost=new_sku.standard_unit_cost,
        currency=new_sku.currency,
        weight_kg=new_sku.weight_kg,
        created_at=new_sku.created_at,
        locations=new_sku.locations,
    )

async def sku_update_service(db: AsyncSession, id: int, sku_data: dict) -> SkuListItemSchema:
    stmt = select(SKU).where(SKU.id == id).options(selectinload(SKU.locations))
    result = await db.execute(stmt)
    sku = result.scalar_one_or_none()
    if not sku:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU not found"
        )
    for key, value in sku_data.items():
        setattr(sku, key, value)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Conflicting data provided"
        )
    stmt = select(SKU).where(SKU.id == sku.id).options(selectinload(SKU.locations))
    result = await db.execute(stmt)
    sku = result.scalar_one_or_none()
    return SkuListItemSchema(
        id=sku.id,
        sku_code=sku.sku_code,
        product_name=sku.product_name,
        standard_unit_cost=sku.standard_unit_cost,
        currency=sku.currency,
        weight_kg=sku.weight_kg,
        created_at=sku.created_at,
        locations=sku.locations,
    )

async def sku_delete_service(db: AsyncSession, id: int) -> None:
    stmt = select(SKU).where(SKU.id == id)
    result = await db.execute(stmt)
    sku = result.scalar_one_or_none()
    if not sku:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU not found"
        )
    await db.delete(sku)
    await db.commit()
    return None

async def get_sku_locations_list(
    request: Request,
    db: AsyncSession,
    filters: dict,
    page: int,
    per_page: int
):
    stmt = select(SkuLocation)
    if filters.get("sku_code"):
        stmt = stmt.where(SkuLocation.sku_code.ilike(f"%{filters['sku_code']}%"))
    if filters.get("location_code"):
        stmt = stmt.where(SkuLocation.location_code.ilike(f"%{filters['location_code']}%"))

    result = await pagination_helper(
        request=request, db=db, stmt=stmt.order_by(SkuLocation.id.asc()), page=page, per_page=per_page
    )

    items_response = []
    for item in result["items"]:
        items_response.append(
            {
                "id": item.id,
                "sku_id": item.sku_id,
                "sku_code": item.sku_code,
                "location_code": item.location_code,
                "quantity_on_hand": item.quantity_on_hand,
                "is_primary": item.is_primary,
                "updated_at": item.updated_at,
            }
        )

    return SkuLocationListSchema(
        items=items_response,
        total_items=result["total_items"],
        total_pages=result["total_pages"],
        prev_page=result["prev_page"],
        next_page=result["next_page"],
    )



async def get_sku_location_by_id(db: AsyncSession, id: int) -> SkuLocation:
    stmt = select(SkuLocation).where(SkuLocation.id == id)
    result = await db.execute(stmt)
    result = result.scalar_one_or_none()
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU location not found"
        )
    return result
