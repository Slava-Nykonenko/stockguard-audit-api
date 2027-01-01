from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from fastapi import HTTPException, Request, status
from sqlalchemy import asc, case, desc, func, select, and_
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
    GoodsDispatchRetrieveSchema,
    InvoiceLineListItemSchema,
    SkuListItemSchema,
    SkuListViewSchema,
    SkuLocationListItemSchema,
    SkuLocationListSchema,
    StockMovementAdjustmentRetrieveSchema,
    StockMovementTransferRetrieveSchema,
    StockMovementViewSchema,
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


def _parse_positive_decimal(raw: object, field_name: str) -> Decimal:
    if raw is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{field_name} is required.",
        )
    try:
        val = Decimal(str(raw))
    except InvalidOperation as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{field_name} must be a valid decimal.",
        ) from exc
    if val <= Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{field_name} must be positive.",
        )
    return val


def _exceeds_pct_tolerance(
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


def classify_severity(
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
    cost_diff, cost_pct = _exceeds_pct_tolerance(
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
        qty = Decimal(str(product_data.get("invoiced_qty") or "1"))
        unit_delta = abs(actual_cost - expected_cost)
        line_variance_eur = (unit_delta * qty).quantize(TWO_DP, rounding=ROUND_HALF_UP)

        anomalies.append(
            Anomaly(
                sku_code=existing_sku.sku_code,
                anomaly_type=anomaly_type,
                severity=classify_severity(
                    anomaly_type=anomaly_type,
                    abs_variance_pct=abs_pct,
                    abs_variance_eur=line_variance_eur,
                ),
                expected_value=expected_cost,
                actual_value=actual_cost,
                variance_value_eur=line_variance_eur,
                details=f"Existing={expected_cost}, Invoiced={actual_cost}, qty={qty}, delta_pct={cost_pct}%",
            )
        )

    weight_kg = product_data.get("weight_kg")
    weight_diff, weight_pct = _exceeds_pct_tolerance(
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
                severity=classify_severity(
                    anomaly_type=anomaly_type, abs_variance_pct=abs_pct
                ),
                expected_value=expected_weight,
                actual_value=actual_weight,
                variance_value_eur=None,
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
                severity=classify_severity(anomaly_type=AnomalyTypeEnum.NAME_MISMATCH),
                details=f"Existing='{existing_sku.product_name}', Received='{incoming_name}'",
            )
        )

    incoming_currency = product_data.get("currency")
    if incoming_currency and incoming_currency != existing_sku.currency:
        anomalies.append(
            Anomaly(
                sku_code=existing_sku.sku_code,
                anomaly_type=AnomalyTypeEnum.CURRENCY_MISMATCH,
                severity=classify_severity(
                    anomaly_type=AnomalyTypeEnum.CURRENCY_MISMATCH
                ),
                details=f"Existing='{existing_sku.currency}', Received='{incoming_currency}'",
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
                severity=classify_severity(
                    anomaly_type=AnomalyTypeEnum.NEGATIVE_STOCK, negative_stock=True
                ),
                details=f"Location={sku_location.location_code}, qty={sku_location.quantity_on_hand}",
            )
            db.add(anomaly)
            await db.flush()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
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
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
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
    stmt = (
        select(InvoiceLine)
        .where(
            and_(InvoiceLine.invoice_id == invoice_id, InvoiceLine.sku_code == sku_code)
        )
        .with_for_update()
    )
    existing_invoice = (await db.execute(stmt)).scalar_one_or_none()
    if existing_invoice:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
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
    quantity = _parse_positive_decimal(
        raw=product_data.get("invoiced_qty"),
        field_name="invoiced_qty",
    )
    if quantity <= Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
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
            if product_data["standard_unit_cost"] is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Standard unit cost is missing",
                )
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
    stmt = (
        select(Anomaly)
        .where(Anomaly.id == anomaly_id)
        .options(selectinload(Anomaly.run))
    )
    result = await db.execute(stmt)
    anomaly = result.scalar_one_or_none()
    if anomaly is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Anomaly not found"
        )
    return AnomalyViewSchema.model_validate(anomaly)


async def _select_bins_for_dispatch(
    db: AsyncSession,
    sku_id: int,
    quantity: Decimal,
    *,
    location_code: str | None = None,
) -> list[tuple[SkuLocation, Decimal]]:
    if location_code:
        stmt = (
            select(SkuLocation)
            .where(
                SkuLocation.sku_id == sku_id,
                SkuLocation.location_code == location_code,
            )
            .with_for_update()
        )
        row = (await db.execute(stmt)).scalar_one_or_none()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"SKU is not assigned to location {location_code}.",
            )
        if row.quantity_on_hand < quantity:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Insufficient stock in requested location {location_code}.",
            )
        return [(row, quantity)]

    stmt = (
        select(SkuLocation)
        .where(
            SkuLocation.sku_id == sku_id,
            SkuLocation.quantity_on_hand > Decimal("0"),
        )
        .order_by(
            SkuLocation.is_primary.asc(),
            SkuLocation.updated_at.asc(),
            SkuLocation.id.asc(),
        )
        .with_for_update()
    )
    rows = list((await db.execute(stmt)).scalars().all())

    remaining = quantity
    plan: list[tuple[SkuLocation, Decimal]] = []
    for row in rows:
        if remaining <= Decimal("0"):
            break
        take = min(row.quantity_on_hand, remaining)
        plan.append((row, take))
        remaining -= take

    if remaining > Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Insufficient total stock across locations.",
        )
    return plan


async def goods_dispatch_service(db: AsyncSession, dispatching_data: dict):
    quantity = _parse_positive_decimal(
        raw=dispatching_data.get("quantity"), field_name="quantity"
    )
    if quantity <= Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Quantity must be positive.",
        )
    sku_code = dispatching_data.get("sku_code")
    sku_stmt = (
        select(SKU).where(SKU.sku_code == sku_code).options(selectinload(SKU.locations))
    )
    sku = (await db.execute(sku_stmt)).scalar_one_or_none()
    if not sku:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"The SKU {sku_code} not found.",
        )

    skulocations_stmt = select(SkuLocation).where(SkuLocation.sku_code == sku_code)
    sku_locations_rows = list((await db.execute(skulocations_stmt)).scalars().all())
    num_locations = len(sku_locations_rows)
    if num_locations == 0:
        anomaly = Anomaly(
            sku_code=sku_code,
            anomaly_type=AnomalyTypeEnum.ORPHAN_SKU,
            severity=classify_severity(anomaly_type=AnomalyTypeEnum.ORPHAN_SKU),
            details=f"Orphan SKU {sku_code} detected",
        )
        db.add(anomaly)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="SkuLocations not found. An orphan SKU was detected, and an anomaly record has been created.",
        )

    requested_location = dispatching_data.get("location_code")
    plan: list[tuple[SkuLocation, Decimal]] = await _select_bins_for_dispatch(
        db=db,
        sku_id=sku.id,
        quantity=quantity,
        location_code=requested_location,
    )

    pick_from: list[tuple[str, Decimal]] = []
    for loc, qty in plan:
        loc.quantity_on_hand -= qty
        if loc.quantity_on_hand == Decimal("0"):
            remaining_qty = (
                await db.execute(
                    select(
                        func.coalesce(
                            func.sum(SkuLocation.quantity_on_hand), Decimal("0")
                        )
                    ).where(SkuLocation.location_code == loc.location_code)
                )
            ).scalar_one()
            if remaining_qty == Decimal("0"):
                location = (
                    await db.execute(
                        select(Location)
                        .where(Location.location_code == loc.location_code)
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if location and location.is_active:
                    location.is_free = True

        pick_from.append((loc.location_code, qty))
        await db.flush()

    stock_movement = StockMovement(
        sku_code=sku_code,
        movement_type=MovementTypeEnum.DISPATCH,
        quantity=quantity,
        reference_id=dispatching_data.get("reference_id"),
        notes=dispatching_data.get("notes"),
    )
    db.add(stock_movement)

    try:
        await db.commit()
        await db.refresh(stock_movement)
        sku_stmt = (
            select(SKU)
            .where(SKU.sku_code == sku_code)
            .options(selectinload(SKU.locations))
        )
        refreshed_sku = (await db.execute(sku_stmt)).scalar_one()
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflicting dispatch data. {exc}",
        ) from exc

    return GoodsDispatchRetrieveSchema(
        sku=SkuListItemSchema.model_validate(refreshed_sku),
        pick_from=pick_from,
        total_quantity=quantity,
        stock_movement=StockMovementViewSchema.model_validate(stock_movement),
    )


async def transfer_stock_service(db: AsyncSession, payload: dict):
    qty = _parse_positive_decimal(payload.get("quantity"), "quantity")
    raw_src = payload.get("source_location_code")
    raw_dst = payload.get("target_location_code")
    if (
        not isinstance(raw_src, str)
        or not isinstance(raw_dst, str)
        or not raw_src
        or not raw_dst
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="source_location_code and target_location_code are required.",
        )
    source_location_code: str = raw_src
    target_location_code: str = raw_dst
    if source_location_code == target_location_code:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Source and target locations must be different.",
        )

    sku = (
        await db.execute(select(SKU).where(SKU.sku_code == payload.get("sku_code")))
    ).scalar_one_or_none()
    if sku is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="SKU not found."
        )

    first_code, second_code = sorted([source_location_code, target_location_code])
    rows = (
        (
            await db.execute(
                select(SkuLocation)
                .where(
                    SkuLocation.sku_id == sku.id,
                    SkuLocation.location_code.in_([first_code, second_code]),
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    by_code = {row.location_code: row for row in rows}

    src = by_code.get(source_location_code)
    if src is None or src.quantity_on_hand < qty:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Insufficient stock in source location.",
        )

    dst = by_code.get(target_location_code)
    if dst is None:
        dst_loc = (
            await db.execute(
                select(Location)
                .where(
                    Location.location_code == target_location_code,
                    Location.is_active.is_(True),
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if dst_loc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target active location not found.",
            )
        has_primary = (
            await db.execute(
                select(SkuLocation.id).where(
                    SkuLocation.sku_id == sku.id, SkuLocation.is_primary.is_(True)
                )
            )
        ).scalar_one_or_none() is not None
        dst = SkuLocation(
            sku_id=sku.id,
            sku_code=sku.sku_code,
            location_code=target_location_code,
            quantity_on_hand=Decimal("0"),
            is_primary=not has_primary,
        )
        dst_loc.is_free = False
        db.add(dst)
        await db.flush()

    src.quantity_on_hand -= qty
    dst.quantity_on_hand += qty

    remaining_src = (
        await db.execute(
            select(
                func.coalesce(func.sum(SkuLocation.quantity_on_hand), Decimal("0"))
            ).where(SkuLocation.location_code == source_location_code)
        )
    ).scalar_one()
    if remaining_src == Decimal("0"):
        src_loc = (
            await db.execute(
                select(Location)
                .where(Location.location_code == source_location_code)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if src_loc and src_loc.is_active:
            src_loc.is_free = True
    notes = (
        payload.get("notes")
        or f"Transfer {source_location_code} -> {target_location_code}"
    )
    reference_id = payload.get("reference_id")
    stock_movement = StockMovement(
        sku_code=sku.sku_code,
        movement_type=MovementTypeEnum.TRANSFER,
        quantity=qty,
        reference_id=reference_id,
        notes=notes,
    )
    db.add(stock_movement)
    try:
        await db.commit()
        await db.refresh(stock_movement)
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflicting data. {exc}",
        ) from exc

    return StockMovementTransferRetrieveSchema(
        stock_movement=StockMovementViewSchema.model_validate(stock_movement),
        source_location_code=src.location_code,
        target_location_code=dst.location_code,
    )


async def adjust_stock_service(db: AsyncSession, payload: dict):
    raw_delta = payload.get("quantity")
    if raw_delta is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Quantity is required.",
        )
    delta_quantity = (
        raw_delta if isinstance(raw_delta, Decimal) else Decimal(str(raw_delta))
    )
    sku_code = payload.get("sku_code")
    location_code = payload.get("location_code")
    reference_id = payload.get("reference_id")
    notes = payload.get("notes")
    anomalies: list[Anomaly] = []
    sku_location: SkuLocation | None = None
    if delta_quantity == Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Adjustment quantity cannot be zero.",
        )

    sku = (
        await db.execute(select(SKU).where(SKU.sku_code == sku_code).with_for_update())
    ).scalar_one_or_none()

    if sku is None:
        anomaly = Anomaly(
            sku_code=sku_code,
            anomaly_type=AnomalyTypeEnum.ORPHAN_SKU,
            severity=classify_severity(anomaly_type=AnomalyTypeEnum.ORPHAN_SKU),
            actual_value=delta_quantity,
            details=f"Adjustment for unknown SKU {sku_code}: delta={delta_quantity}, notes={notes}",
        )
        db.add(anomaly)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unknown SKU; logged ORPHAN_SKU anomaly without creating master SKU.",
        )

    if delta_quantity < Decimal("0"):
        qty = abs(delta_quantity)
        plan = await _select_bins_for_dispatch(
            db=db, sku_id=sku.id, quantity=qty, location_code=location_code
        )
        for loc, take in plan:
            loc.quantity_on_hand -= take
        anomaly_type = AnomalyTypeEnum.MISSING_STOCK
        movement_qty = -qty
    else:
        sku_location, loc_anomaly = await create_or_update_sku_location(
            db=db, sku=sku, quantity=delta_quantity, location_code=location_code
        )
        anomaly_type = AnomalyTypeEnum.SURPLUS_STOCK
        movement_qty = delta_quantity
        anomalies.extend(loc_anomaly)

    eur_impact = (abs(delta_quantity) * sku.standard_unit_cost).quantize(
        TWO_DP, rounding=ROUND_HALF_UP
    )
    anomaly = Anomaly(
        sku_code=sku.sku_code,
        anomaly_type=anomaly_type,
        severity=classify_severity(
            anomaly_type=anomaly_type, abs_variance_eur=eur_impact
        ),
        expected_value=Decimal("0"),
        actual_value=delta_quantity,
        variance_value_eur=eur_impact,
        details=notes or f"Manual adjustment ref={reference_id}",
    )
    db.add(anomaly)
    stock_movement = StockMovement(
        sku_code=sku.sku_code,
        movement_type=MovementTypeEnum.ADJUSTMENT,
        quantity=movement_qty,
        reference_id=reference_id,
        notes=notes,
    )
    db.add(stock_movement)
    try:
        await db.commit()
        await db.refresh(stock_movement)
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflicting data. {exc}",
        ) from exc

    return StockMovementAdjustmentRetrieveSchema(
        sku_location=SkuLocationListItemSchema.model_validate(sku_location)
        if sku_location
        else None,
        stock_movement=StockMovementViewSchema.model_validate(stock_movement),
        anomalies=[AnomalyListItemSchema.model_validate(anomaly)],
    )
