from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import (
    SKU,
    Anomaly,
    AnomalyTypeEnum,
    InvoiceLine,
    MovementTypeEnum,
    ReconciliationBalance,
    ReconciliationRun,
    SkuLocation,
    StockMovement,
)
from app.services.inventory import _exceeds_pct_tolerance, classify_severity

TWO_DP = Decimal("0.01")
ZERO = Decimal("0")


@dataclass
class MatchSummary:
    total_skus_checked: int
    anomalies_found: int
    balances_recorded: int
    anomalies: list[Anomaly]
    balances: list[ReconciliationBalance]


def _period_bounds_utc(period_start: date, period_end: date) -> tuple[datetime, datetime]:
    start_dt = datetime.combine(period_start, time.min, tzinfo=timezone.utc)
    end_exclusive_dt = datetime.combine(period_end, time.min, tzinfo=timezone.utc)

    from datetime import timedelta

    return start_dt, end_exclusive_dt + timedelta(days=1)


async def _load_opening_balances(
    db: AsyncSession,
    sku_codes: set[str],
    period_start: date,
) -> dict[str, Decimal]:
    if not sku_codes:
        return {}

    snap_stmt = (
        select(
            ReconciliationBalance.sku_code,
            ReconciliationBalance.expected_closing_qty,
        )
        .join(ReconciliationRun, ReconciliationRun.id == ReconciliationBalance.run_id)
        .where(
            ReconciliationBalance.sku_code.in_(sku_codes),
            ReconciliationRun.period_end < period_start,
        )
        .distinct(ReconciliationBalance.sku_code)
        .order_by(
            ReconciliationBalance.sku_code,
            ReconciliationRun.period_end.desc(),
            ReconciliationRun.id.desc(),
        )
    )
    snapshots = {
        code: Decimal(qty)
        for code, qty in (await db.execute(snap_stmt)).all()
    }

    missing_codes = sku_codes - set(snapshots)
    opening = dict(snapshots)
    if not missing_codes:
        return opening

    start_dt, _ = _period_bounds_utc(period_start, period_start)
    ledger_stmt = (
        select(
            StockMovement.sku_code,
            StockMovement.movement_type,
            func.coalesce(func.sum(StockMovement.quantity), ZERO),
        )
        .where(
            StockMovement.sku_code.in_(missing_codes),
            StockMovement.occurred_at < start_dt,
        )
        .group_by(StockMovement.sku_code, StockMovement.movement_type)
    )
    for code, mtype, qty in (await db.execute(ledger_stmt)).all():
        signed = -Decimal(qty) if mtype == MovementTypeEnum.DISPATCH else Decimal(qty)
        opening[code] = opening.get(code, ZERO) + signed

    for code in missing_codes:
        opening.setdefault(code, ZERO)
    return opening


async def run_three_way_match(
    db: AsyncSession,
    *,
    run: ReconciliationRun,
    period_start: date,
    period_end: date,
    tolerance_pct: Decimal,
) -> MatchSummary:
    start_dt, end_exclusive_dt = _period_bounds_utc(period_start, period_end)

    skus = list((await db.execute(select(SKU))).scalars().all())
    sku_map = {s.sku_code: s for s in skus}

    stock_rows = (
        await db.execute(
            select(
                SkuLocation.sku_code,
                func.coalesce(func.sum(SkuLocation.quantity_on_hand), ZERO),
            ).group_by(SkuLocation.sku_code)
        )
    ).all()
    actual_stock = {code: Decimal(qty) for code, qty in stock_rows}

    mov_rows = (
        await db.execute(
            select(
                StockMovement.sku_code,
                StockMovement.movement_type,
                func.coalesce(func.sum(StockMovement.quantity), ZERO),
            )
            .where(
                StockMovement.occurred_at >= start_dt,
                StockMovement.occurred_at < end_exclusive_dt,
            )
            .group_by(StockMovement.sku_code, StockMovement.movement_type)
        )
    ).all()

    period_deltas: dict[str, Decimal] = {}
    for code, mtype, qty in mov_rows:
        signed = -Decimal(qty) if mtype == MovementTypeEnum.DISPATCH else Decimal(qty)
        period_deltas[code] = period_deltas.get(code, ZERO) + signed

    inv_rows = list(
        (
            await db.execute(
                select(InvoiceLine).where(
                    InvoiceLine.invoice_date >= period_start,
                    InvoiceLine.invoice_date <= period_end,
                )
            )
        )
        .scalars()
        .all()
    )

    all_codes = (
        set(sku_map)
        | set(actual_stock)
        | set(period_deltas)
        | {inv.sku_code for inv in inv_rows}
    )
    opening_balances = await _load_opening_balances(db, all_codes, period_start)

    anomalies: list[Anomaly] = []
    balances: list[ReconciliationBalance] = []
    anomalous_codes: set[str] = set()

    for inv in inv_rows:
        sku = sku_map.get(inv.sku_code)
        if sku is None:
            continue
        if inv.sku_code and sku.currency != "EUR":
            # Keep EUR variance consistent; extend with FX conversion when needed
            pass

        exceeded, pct = _exceeds_pct_tolerance(
            sku.standard_unit_cost, inv.invoiced_unit_cost, tolerance_pct
        )
        if exceeded:
            atype = (
                AnomalyTypeEnum.OVERBILLED
                if inv.invoiced_unit_cost > sku.standard_unit_cost
                else AnomalyTypeEnum.UNDERBILLED
            )
            abs_pct = abs(pct) if pct is not None else ZERO
            eur_impact = (
                abs(inv.invoiced_unit_cost - sku.standard_unit_cost) * inv.invoiced_qty
            ).quantize(TWO_DP, rounding=ROUND_HALF_UP)
            anomalies.append(
                Anomaly(
                    run_id=run.id,
                    sku_code=inv.sku_code,
                    anomaly_type=atype,
                    severity=classify_severity(
                        anomaly_type=atype,
                        abs_variance_pct=abs_pct,
                        tolerance_pct=tolerance_pct,
                        abs_variance_eur=eur_impact,
                    ),
                    expected_value=sku.standard_unit_cost,
                    actual_value=inv.invoiced_unit_cost,
                    variance_value_eur=eur_impact,
                    details=(
                        f"Invoice {inv.invoice_id}: std={sku.standard_unit_cost}, "
                        f"invoiced={inv.invoiced_unit_cost}, delta_pct={pct}%."
                    ),
                )
            )
            anomalous_codes.add(inv.sku_code)

    for code in sorted(all_codes):
        sku = sku_map.get(code)
        opening_qty = opening_balances.get(code, ZERO)
        delta_qty = period_deltas.get(code, ZERO)
        expected_closing_qty = opening_qty + delta_qty
        actual_qty = actual_stock.get(code, ZERO)
        variance_qty = actual_qty - expected_closing_qty

        eur_variance: Decimal | None = None
        if sku is None:
            anomalies.append(
                Anomaly(
                    run_id=run.id,
                    sku_code=code,
                    anomaly_type=AnomalyTypeEnum.ORPHAN_SKU,
                    severity=classify_severity(anomaly_type=AnomalyTypeEnum.ORPHAN_SKU),
                    expected_value=expected_closing_qty,
                    actual_value=actual_qty,
                    variance_value_eur=None,
                    details=(
                        f"SKU {code} referenced in stock/movements/invoices "
                        "without master SKU record."
                    ),
                )
            )
            anomalous_codes.add(code)
        elif variance_qty != ZERO:
            atype = (
                AnomalyTypeEnum.MISSING_STOCK
                if variance_qty < ZERO
                else AnomalyTypeEnum.SURPLUS_STOCK
            )
            eur_variance = (abs(variance_qty) * sku.standard_unit_cost).quantize(
                TWO_DP, rounding=ROUND_HALF_UP
            )
            anomalies.append(
                Anomaly(
                    run_id=run.id,
                    sku_code=code,
                    anomaly_type=atype,
                    severity=classify_severity(
                        anomaly_type=atype,
                        abs_variance_eur=eur_variance,
                    ),
                    expected_value=expected_closing_qty,
                    actual_value=actual_qty,
                    variance_value_eur=eur_variance,
                    details=(
                        f"Period {period_start}..{period_end}: opening={opening_qty}, "
                        f"delta={delta_qty}, expected={expected_closing_qty}, actual={actual_qty}."
                    ),
                )
            )
            anomalous_codes.add(code)

        should_snapshot = (
            delta_qty != ZERO
            or expected_closing_qty != ZERO
            or actual_qty != ZERO
            or code in anomalous_codes
        )
        if should_snapshot:
            balances.append(
                ReconciliationBalance(
                    run_id=run.id,
                    sku_code=code,
                    opening_qty=opening_qty,
                    period_delta_qty=delta_qty,
                    expected_closing_qty=expected_closing_qty,
                    actual_closing_qty=actual_qty,
                    variance_qty=variance_qty,
                    variance_value_eur=eur_variance,
                )
            )

    if anomalies:
        db.add_all(anomalies)
    if balances:
        db.add_all(balances)

    run.total_skus_checked = len(sku_map)
    run.anomalies_found = len(anomalies)
    await db.flush()

    return MatchSummary(
        total_skus_checked=len(sku_map),
        anomalies_found=len(anomalies),
        balances_recorded=len(balances),
        anomalies=anomalies,
        balances=balances,
    )
