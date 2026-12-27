from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, Request, status
from sqlalchemy import asc, case, desc, select, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.inventory import (
    SKU,
    Anomaly,
    AnomalyTypeEnum,
    InvoiceLine,
    Location,
    MovementTypeEnum,
    SeverityEnum,
    SkuLocation,
    StockMovement,
)
from app.schemas.inventory import (
    AnomalyListItemSchema,
    AnomalyListViewSchema,
    AnomalyViewSchema,
    GoodReceivedRetrieveSchema,
    InvoiceLineListItemSchema,
    ReconciliationRunListViewSchema,
    SkuListItemSchema,
    SkuListViewSchema,
    SkuLocationListItemSchema,
    SkuLocationListSchema,
)
from app.utils.helpers import pagination_helper


TWO_DP = Decimal("0.01")


async def get_skus_list(
    request: Request,
    db: AsyncSession,
    filters: dict,
    page: int,
    per_page: int,
    sort_by: str,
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
        request=request,
        db=db,
        stmt=stmt,
        page=page,
        per_page=per_page,
        load_options=[selectinload(SKU.locations)],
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
                locations=[
                    SkuLocationListItemSchema.model_validate(loc)
                    for loc in item.locations
                ],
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
    sku = result.scalar_one_or_none()
    if not sku:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU not found"
        )
    return sku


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
    loaded_sku = result.scalar_one_or_none()
    if loaded_sku is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU reload failed"
        )
    return SkuListItemSchema(
        id=loaded_sku.id,
        sku_code=loaded_sku.sku_code,
        product_name=loaded_sku.product_name,
        standard_unit_cost=loaded_sku.standard_unit_cost,
        currency=loaded_sku.currency,
        weight_kg=loaded_sku.weight_kg,
        created_at=loaded_sku.created_at,
        locations=[
            SkuLocationListItemSchema.model_validate(loc)
            for loc in loaded_sku.locations
        ],
    )


async def sku_update_service(
    db: AsyncSession, id: int, sku_data: dict
) -> SkuListItemSchema:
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
    if sku is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU reload failed"
        )
    return SkuListItemSchema(
        id=sku.id,
        sku_code=sku.sku_code,
        product_name=sku.product_name,
        standard_unit_cost=sku.standard_unit_cost,
        currency=sku.currency,
        weight_kg=sku.weight_kg,
        created_at=sku.created_at,
        locations=[
            SkuLocationListItemSchema.model_validate(loc) for loc in sku.locations
        ],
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
    request: Request, db: AsyncSession, filters: dict, page: int, per_page: int
):
    stmt = select(SkuLocation)
    if filters.get("sku_code"):
        stmt = stmt.where(SkuLocation.sku_code.ilike(f"%{filters['sku_code']}%"))
    if filters.get("location_code"):
        stmt = stmt.where(
            SkuLocation.location_code.ilike(f"%{filters['location_code']}%")
        )

    result = await pagination_helper(
        request=request,
        db=db,
        stmt=stmt.order_by(SkuLocation.id.asc()),
        page=page,
        per_page=per_page,
    )

    items_response = []
    for item in result["items"]:
        items_response.append(SkuLocationListItemSchema.model_validate(item))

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
    sku_location = result.scalar_one_or_none()
    if not sku_location:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU location not found"
        )
    return sku_location


async def _exceeds_pct_tolerance(
    expected: Decimal | None, actual: Decimal | None, tolerance_pct: Decimal
) -> tuple[bool, Decimal | None]:
    if expected is None or actual is None:
        return False, None
    if expected == Decimal("0"):
        return (actual != Decimal("0")), None
    pct = (((actual - expected) / expected) * Decimal("100")).quantize(
        TWO_DP, rounding=ROUND_HALF_UP
    )
    return abs(pct) > tolerance_pct, pct


async def classify_severity(
    anomaly_type: AnomalyTypeEnum,
    *,
    abs_variance_pct: Decimal = Decimal("0"),
    tolerance_pct: Decimal = Decimal("5.00"),
    abs_variance_eur: Decimal = Decimal("0"),
    negative_stock: bool = False,
) -> SeverityEnum:
    if negative_stock:
        return SeverityEnum.HIGH
    if anomaly_type == AnomalyTypeEnum.CURRENCY_MISMATCH:
        return SeverityEnum.MEDIUM

    if anomaly_type == AnomalyTypeEnum.OVERBILLED:
        if abs_variance_eur >= Decimal("1000") or abs_variance_pct > Decimal("25"):
            return SeverityEnum.HIGH
        if abs_variance_eur >= Decimal(
            "250"
        ) or abs_variance_pct > tolerance_pct * Decimal("2"):
            return SeverityEnum.MEDIUM
        return SeverityEnum.LOW

    if anomaly_type == AnomalyTypeEnum.UNDERBILLED:
        if abs_variance_eur >= Decimal("2500"):
            return SeverityEnum.HIGH
        if abs_variance_eur >= Decimal(
            "500"
        ) or abs_variance_pct > tolerance_pct * Decimal("2"):
            return SeverityEnum.MEDIUM
        return SeverityEnum.LOW

    if anomaly_type == AnomalyTypeEnum.MISSING_STOCK:
        if abs_variance_eur >= Decimal("1000"):
            return SeverityEnum.HIGH
        if abs_variance_eur >= Decimal("100"):
            return SeverityEnum.MEDIUM
        return SeverityEnum.LOW

    if anomaly_type == AnomalyTypeEnum.SURPLUS_STOCK:
        if abs_variance_eur >= Decimal("1500"):
            return SeverityEnum.HIGH
        if abs_variance_eur >= Decimal("250"):
            return SeverityEnum.MEDIUM
        return SeverityEnum.LOW

    if abs_variance_eur >= Decimal("1000"):
        return SeverityEnum.HIGH
    if abs_variance_eur > Decimal("0"):
        return SeverityEnum.MEDIUM
    return SeverityEnum.LOW


async def detect_receipt_discrepancies(
    db: AsyncSession,
    existing_sku: SKU,
    product_data: dict,
    *,
    cost_tolerance_pct: Decimal = Decimal("5.00"),
    weight_tolerance_pct: Decimal = Decimal("2.00"),
) -> list[Anomaly]:
    anomalies: list[Anomaly] = []

    invoiced_cost = product_data.get("standard_unit_cost")
    cost_diff, cost_pct = await _exceeds_pct_tolerance(
        existing_sku.standard_unit_cost, invoiced_cost, cost_tolerance_pct
    )
    if (
        cost_diff
        and invoiced_cost is not None
        and existing_sku.standard_unit_cost is not None
    ):
        expected_cost = Decimal(str(existing_sku.standard_unit_cost))
        actual_cost = Decimal(str(invoiced_cost))
        anomaly_type = (
            AnomalyTypeEnum.OVERBILLED
            if actual_cost > expected_cost
            else AnomalyTypeEnum.UNDERBILLED
        )
        abs_pct = abs(cost_pct) if cost_pct is not None else Decimal("0")
        anomalies.append(
            Anomaly(
                sku_code=existing_sku.sku_code,
                anomaly_type=anomaly_type,
                severity=await classify_severity(
                    anomaly_type=anomaly_type, abs_variance_pct=abs_pct
                ),
                expected_value=expected_cost,
                actual_value=actual_cost,
                variance_value_eur=abs(actual_cost - expected_cost),
                details=(
                    f"Existing={expected_cost}, "
                    f"Invoiced={actual_cost}, delta_pct={cost_pct}%"
                ),
            )
        )

    weight_kg = product_data.get("weight_kg")
    weight_diff, weight_pct = await _exceeds_pct_tolerance(
        existing_sku.weight_kg, weight_kg, weight_tolerance_pct
    )
    if weight_diff:
        expected_weight = Decimal(str(existing_sku.weight_kg))
        actual_weight = Decimal(str(weight_kg))
        anomaly_type = (
            AnomalyTypeEnum.UNDERWEIGHT
            if expected_weight > actual_weight
            else AnomalyTypeEnum.OVERWEIGHT
        )
        abs_pct = abs(weight_pct) if weight_pct is not None else Decimal("0")
        anomalies.append(
            Anomaly(
                sku_code=existing_sku.sku_code,
                anomaly_type=anomaly_type,
                severity=await classify_severity(
                    anomaly_type=anomaly_type, abs_variance_pct=abs_pct
                ),
                expected_value=expected_weight,
                actual_value=actual_weight,
                variance_value_eur=abs(actual_weight - expected_weight),
                details=(
                    f"Existing={expected_weight}, "
                    f"Received={actual_weight}, delta_pct={abs_pct}%"
                ),
            )
        )

    incoming_name = product_data.get("product_name")
    if (
        incoming_name
        and existing_sku.product_name.strip().lower() != incoming_name.strip().lower()
    ):
        anomalies.append(
            Anomaly(
                sku_code=existing_sku.sku_code,
                anomaly_type=AnomalyTypeEnum.NAME_MISMATCH,
                severity=await classify_severity(
                    anomaly_type=AnomalyTypeEnum.NAME_MISMATCH
                ),
                details=f"Existing='{existing_sku.product_name}', Received='{incoming_name}'",
            )
        )

    incoming_currency = product_data.get("currency")
    if incoming_currency and incoming_currency != existing_sku.currency:
        anomalies.append(
            Anomaly(
                sku_code=existing_sku.sku_code,
                anomaly_type=AnomalyTypeEnum.CURRENCY_MISMATCH,
                severity= await classify_severity(
                    anomaly_type=AnomalyTypeEnum.CURRENCY_MISMATCH
                ),
                details=f"Existing='{existing_sku.currency}', Received='{incoming_currency}'"
            )
        )
    if anomalies:
        db.add_all(anomalies)
        await db.flush()

    return anomalies


async def create_or_update_sku_location(
    db: AsyncSession,
    sku: SKU,
    quantity: Decimal,
    *,
    location_code: str | None = None,
) -> tuple[SkuLocation, list[Anomaly]]:
    anomalies: list[Anomaly] = []

    if location_code:
        stmt = (
            select(SkuLocation)
            .where(
                and_(
                    SkuLocation.sku_id == sku.id,
                    SkuLocation.location_code == location_code,
                )
            )
            .with_for_update()
        )
        sku_location = (await db.execute(stmt)).scalar_one_or_none()
    else:
        stmt = (
            select(SkuLocation)
            .where(and_(SkuLocation.sku_id == sku.id, SkuLocation.is_primary.is_(True)))
            .with_for_update()
        )
        sku_location = (await db.execute(stmt)).scalar_one_or_none()

    if sku_location is not None:
        if sku_location.quantity_on_hand < Decimal("0"):
            anomaly = Anomaly(
                sku_code=sku.sku_code,
                anomaly_type=AnomalyTypeEnum.NEGATIVE_STOCK,
                severity=await classify_severity(
                    anomaly_type=AnomalyTypeEnum.NEGATIVE_STOCK, negative_stock=True
                ),
                details=f"Location={sku_location.location_code}, qty={sku_location.quantity_on_hand}",
            )
            db.add(anomaly)
            await db.flush()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cannot post receipt onto a location with negative balance; review anomalies first.",
            )
        sku_location.quantity_on_hand += quantity
        await db.flush()
        return sku_location, anomalies

    free_loc_stmt = (
        select(Location)
        .where(and_(Location.is_free.is_(True), Location.is_active.is_(True)))
        .order_by(Location.id.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    free_location = (await db.execute(free_loc_stmt)).scalar_one_or_none()
    if free_location is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No free active warehouse locations available. Assign a location manually.",
        )

    has_primary_stmt = (
        select(SkuLocation.id)
        .where(and_(SkuLocation.sku_id == sku.id, SkuLocation.is_primary.is_(True)))
        .limit(1)
    )
    has_primary = (await db.execute(has_primary_stmt)).scalar_one_or_none() is not None

    sku_location = SkuLocation(
        sku_id=sku.id,
        sku_code=sku.sku_code,
        location_code=free_location.location_code,
        quantity_on_hand=quantity,
        is_primary=not has_primary,
    )
    free_location.is_free = False
    db.add(sku_location)
    await db.flush()
    return sku_location, anomalies


async def invoice_create_service(
    db: AsyncSession, sku: SKU, payload: dict
) -> InvoiceLine:
    invoice_id = payload.get("invoice_id")
    sku_code = payload.get("sku_code")
    stmt = select(InvoiceLine).where(
        and_(InvoiceLine.invoice_id == invoice_id, InvoiceLine.sku_code == sku_code)
    )
    existing_invoice = (await db.execute(stmt)).scalar_one_or_none()
    if existing_invoice:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invoice ID {invoice_id} with SKU {sku_code} already exists",
        )
    invoice = InvoiceLine(
        invoice_id=invoice_id,
        supplier_name=payload.get("supplier_name"),
        sku_code=sku_code,
        invoiced_qty=payload.get("invoiced_qty"),
        invoiced_unit_cost=payload.get("standard_unit_cost"),
        invoice_date=payload.get("invoice_date"),
    )
    db.add(invoice)
    await db.flush()
    return invoice


async def goods_received_service(db: AsyncSession, product_data: dict):
    quantity = Decimal(str(product_data.get("invoiced_qty")))
    if quantity <= Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Quantity must be positive.",
        )

    try:
        stmt = (
            select(SKU)
            .where(SKU.sku_code == product_data["sku_code"])
            .with_for_update()
        )
        sku = (await db.execute(stmt)).scalar_one_or_none()

        anomalies: list[Anomaly] = []
        if sku is None:
            sku = SKU(
                sku_code=product_data["sku_code"],
                product_name=product_data["product_name"],
                standard_unit_cost=product_data["standard_unit_cost"],
                currency=product_data.get("currency", "EUR"),
                weight_kg=product_data.get("weight_kg"),
            )
            db.add(sku)
            await db.flush()
        else:
            anomalies.extend(await detect_receipt_discrepancies(db, sku, product_data))

        _, loc_anomalies = await create_or_update_sku_location(
            db=db,
            sku=sku,
            quantity=quantity,
            location_code=product_data.get("location_code"),
        )
        anomalies.extend(loc_anomalies)

        db.add(
            StockMovement(
                sku_code=sku.sku_code,
                movement_type=MovementTypeEnum.RECEIVED,
                quantity=quantity,
                reference_id=product_data.get("reference_id"),
                notes=product_data.get("notes"),
            )
        )
        invoice = await invoice_create_service(db=db, sku=sku, payload=product_data)
        await db.commit()
        await db.refresh(invoice)
        stmt_sku = (
            select(SKU)
            .where(SKU.sku_code == sku.sku_code)
            .options(selectinload(SKU.locations))
        )
        sku_model = (await db.execute(stmt_sku)).scalar_one_or_none()
        if sku_model is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="SKU reload failed",
            )
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflicting receipt data. {exc}",
        ) from exc

    return GoodReceivedRetrieveSchema(
        sku=SkuListItemSchema.model_validate(sku_model),
        invoice=InvoiceLineListItemSchema.model_validate(invoice),
        anomalies=[AnomalyViewSchema.model_validate(anomaly) for anomaly in anomalies],
    )


async def get_anomalies_list(
    request: Request,
    db: AsyncSession,
    filters: dict,
    page: int,
    per_page: int,
    sort_by: str,
):
    stmt = select(Anomaly)
    if filters.get("sku_code"):
        stmt = stmt.where(Anomaly.sku_code == filters["sku_code"])
    if filters.get("anomaly_type"):
        stmt = stmt.where(Anomaly.anomaly_type == filters["anomaly_type"])
    if filters.get("severity"):
        stmt = stmt.where(Anomaly.severity == filters["severity"])
    
    reconciled = filters.get("reconciled")
    if reconciled is True:
        stmt = stmt.where(Anomaly.run_id.is_not(None))
    elif reconciled is False:
        stmt = stmt.where(Anomaly.run_id.is_(None))
    
    if sort_by == "old":
        stmt = stmt.order_by(asc(Anomaly.created_at))
    elif sort_by == "asc_severity" or sort_by == "desc_severity":
        severity_rank = case(
            (Anomaly.severity == SeverityEnum.HIGH, 1),
            (Anomaly.severity == SeverityEnum.MEDIUM, 2),
            (Anomaly.severity == SeverityEnum.LOW, 3),
            else_=4,
        )
        if sort_by == "asc_severity":
            stmt = stmt.order_by(severity_rank.asc(), desc(Anomaly.created_at))
        else:
            stmt = stmt.order_by(severity_rank.desc(), desc(Anomaly.created_at))
    else:
        stmt = stmt.order_by(desc(Anomaly.created_at))

    result = await pagination_helper(
        request=request,
        db=db,
        stmt=stmt,
        page=page,
        per_page=per_page,
        load_options=[selectinload(Anomaly.run)],
    )

    items_response = []
    for item in result["items"]:
        items_response.append(
            AnomalyListItemSchema(
                id=item.id,
                sku_code=item.sku_code,
                created_at=item.created_at,
            )
        )

    return AnomalyListViewSchema(
        items=items_response,
        total_items=result["total_items"],
        total_pages=result["total_pages"],
        prev_page=result["prev_page"],
        next_page=result["next_page"],
    )

async def anomaly_retrieve_service(db: AsyncSession, anomaly_id: int):
    stmt = select(Anomaly).where(Anomaly.id == anomaly_id).options(selectinload(Anomaly.run))
    result = await db.execute(stmt)
    anomaly = result.scalar_one_or_none()
    if anomaly is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Anomaly not found"
        )
    return AnomalyViewSchema.model_validate(anomaly)
