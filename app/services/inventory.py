from fastapi import HTTPException, Request, status
from sqlalchemy import asc, desc, select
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

async def get_sku_by_code(db: AsyncSession, sku_code: str) -> SKU | None:
    stmt = select(SKU).where(SKU.sku_code == sku_code).options(selectinload(SKU.locations))
    result = await db.execute(stmt)
    return result.scalar_one_or_none()

async def get_sku_by_id(db: AsyncSession, id: int) -> SKU | None:
    stmt = select(SKU).where(SKU.id == id).options(selectinload(SKU.locations))
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_sku_location_by_id(db: AsyncSession, id: int) -> SkuLocationViewSchema | None:
    stmt = select(SkuLocation).where(SkuLocation.id == id)
    result = await db.scalar(stmt)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU location not found"
        )
    return SkuLocationViewSchema.model_validate(result)
