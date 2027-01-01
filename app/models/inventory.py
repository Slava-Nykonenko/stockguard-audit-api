import enum
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.db import Base


class MovementTypeEnum(str, enum.Enum):
    OPENING = "opening"
    RECEIVED = "received"
    DISPATCH = "dispatch"
    CYCLE_COUNT = "cycle_count"
    TRANSFER = "transfer"
    ADJUSTMENT = "adjustment"


class AnomalyTypeEnum(str, enum.Enum):
    ORPHAN_SKU = "orphan_sku"
    MISSING_STOCK = "missing_stock"
    SURPLUS_STOCK = "surplus_stock"
    OVERBILLED = "overbilled"
    UNDERBILLED = "underbilled"
    OVERWEIGHT = "overweight"
    UNDERWEIGHT = "underweight"
    NAME_MISMATCH = "name_mismatch"
    NEGATIVE_STOCK = "negative_stock"
    CURRENCY_MISMATCH = "currency_mismatch"


class SeverityEnum(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SKU(Base):
    __tablename__ = "skus"

    id: Mapped[int] = mapped_column(primary_key=True)
    sku_code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    product_name: Mapped[str] = mapped_column(String(255))
    standard_unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    locations: Mapped[list["SkuLocation"]] = relationship(
        back_populates="sku", cascade="all, delete-orphan"
    )


class SkuLocation(Base):
    """Tracks where a SKU is stored and detects occupied-bin collisions."""

    __tablename__ = "sku_locations"
    __table_args__ = (
        UniqueConstraint("location_code", "sku_code", name="uq_location_sku"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sku_id: Mapped[int] = mapped_column(
        ForeignKey("skus.id", ondelete="CASCADE"), index=True
    )
    sku_code: Mapped[str] = mapped_column(String(64), index=True)
    location_code: Mapped[str] = mapped_column(String(64), index=True)
    quantity_on_hand: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0.000")
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    sku: Mapped["SKU"] = relationship(back_populates="locations")


class Location(Base):
    """Represents a physical storage location in the warehouse."""

    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    location_code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_free: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class StockMovement(Base):
    """Append-only inventory ledger."""

    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    sku_code: Mapped[str] = mapped_column(String(64), index=True)
    movement_type: Mapped[MovementTypeEnum] = mapped_column(Enum(MovementTypeEnum))
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    reference_id: Mapped[str | None] = mapped_column(String(100), index=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    notes: Mapped[str | None] = mapped_column(Text)


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"
    __table_args__ = (
        UniqueConstraint("invoice_id", "sku_code", name="uq_invoice_sku"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[str] = mapped_column(String(100), index=True)
    supplier_name: Mapped[str | None] = mapped_column(String(255))
    sku_code: Mapped[str] = mapped_column(String(64), index=True)
    invoiced_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    invoiced_unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    invoice_date: Mapped[date] = mapped_column(Date, index=True)


class ReconciliationBalance(Base):
    __tablename__ = "reconciliation_balances"
    __table_args__ = (
        UniqueConstraint("run_id", "sku_code", name="uq_run_sku_balance"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("reconciliation_runs.id", ondelete="CASCADE"), index=True
    )
    sku_code: Mapped[str] = mapped_column(String(64), index=True)
    opening_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    period_delta_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    expected_closing_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    actual_closing_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    variance_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    variance_value_eur: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    run: Mapped["ReconciliationRun"] = relationship(back_populates="balances")


class ReconciliationRun(Base):
    __tablename__ = "reconciliation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    tolerance_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    total_skus_checked: Mapped[int] = mapped_column(default=0)
    anomalies_found: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    anomalies: Mapped[list["Anomaly"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    balances: Mapped[list["ReconciliationBalance"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class Anomaly(Base):
    __tablename__ = "anomalies"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int | None] = mapped_column(
        ForeignKey("reconciliation_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sku_code: Mapped[str] = mapped_column(String(64), index=True)
    anomaly_type: Mapped[AnomalyTypeEnum] = mapped_column(
        Enum(AnomalyTypeEnum), index=True
    )
    severity: Mapped[SeverityEnum] = mapped_column(Enum(SeverityEnum), index=True)
    expected_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    actual_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    variance_value_eur: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    details: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    run: Mapped["ReconciliationRun"] = relationship(back_populates="anomalies")

