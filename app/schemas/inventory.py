from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.inventory import AnomalyTypeEnum, MovementTypeEnum, SeverityEnum
from app.schemas.base import PaginatedResponse


class FilterParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(1, ge=1, description="Page number")
    per_page: int = Field(
        20,
        ge=1,
        le=100,
        description="Number of items per page. Default is 20, maximum is 100.",
    )


# SKU LOCATIONS SCHEMAS
class SkuLocationBaseSchema(BaseModel):
    location_code: str = Field(
        ..., min_length=1, max_length=100, description="The code of the location"
    )

    model_config = ConfigDict(from_attributes=True)


class SkuLocationCreateSchema(SkuLocationBaseSchema):
    quantity_on_hand: Decimal = Field(
        ..., ge=0, description="The quantity of the SKU at this location"
    )
    is_primary: bool = Field(
        ..., description="Indicates if this is the primary location for the SKU"
    )


class SkuLocationUpdateSchema(BaseModel):
    location_code: str | None = Field(
        None, min_length=1, max_length=100, description="The code of the location"
    )
    quantity_on_hand: Decimal | None = Field(
        None, ge=0, description="The updated quantity of the SKU at this location"
    )
    is_primary: bool | None = Field(
        None, description="Indicates if this is the primary location for the SKU"
    )


class SkuLocationListItemSchema(SkuLocationBaseSchema):
    id: int = Field(..., description="The unique identifier for the SKU location")
    quantity_on_hand: Decimal = Field(
        ..., description="The quantity of the SKU at this location"
    )
    is_primary: bool = Field(
        ..., description="Indicates if this is the primary location for the SKU"
    )


class SkuLocationListSchema(PaginatedResponse[SkuLocationListItemSchema]):
    pass


class SkuLocationFilterParams(FilterParams):
    sku_code: str | None = Field(
        None, description="Search by SKU code (e.g. '?sku_code=SKU123')"
    )
    location_code: str | None = Field(
        None, description="Search by SKU location code (e.g. '?location_code=A-04-B')"
    )


class SkuLocationViewSchema(SkuLocationListItemSchema):
    sku_id: int = Field(..., description="The unique identifier for the associated SKU")
    sku_code: str = Field(..., description="The code of the associated SKU")
    updated_at: datetime = Field(
        ..., description="The timestamp when the SKU location was last updated"
    )


# SKU SCHEMAS
class SkuBaseSchema(BaseModel):
    sku_code: str | None = Field(
        None, min_length=3, max_length=20, description="The code of the product"
    )
    product_name: str | None = Field(
        None, min_length=3, max_length=100, description="The name of the product"
    )

    model_config = ConfigDict(from_attributes=True)


class SkuCreateSchema(SkuBaseSchema):
    standard_unit_cost: Decimal = Field(
        ..., gt=0, description="The standard unit cost of the product"
    )
    currency: str = Field(
        default="EUR",
        min_length=3,
        max_length=3,
        description="The currency of the product's cost",
    )
    weight_kg: Decimal | None = Field(
        None, gt=0, description="The weight of the product in kilograms"
    )


class SkuListItemSchema(SkuCreateSchema):
    id: int = Field(..., description="The unique identifier for the SKU")
    created_at: datetime = Field(
        ..., description="The timestamp when the product was created"
    )
    locations: list[SkuLocationListItemSchema] = Field(
        [], description="The locations associated with the product"
    )


class SkuListViewSchema(PaginatedResponse[SkuListItemSchema]):
    pass


class SkuFilterParams(FilterParams):
    product_name: str | None = Field(
        None, description="Search by product name (e.g. '?product_name=iphone')"
    )
    sku_code: str | None = Field(
        None, description="Search by SKU code (e.g. '?sku_code=SKU123')"
    )
    sort_by: str = Field(
        "new",
        pattern="^(new|alphabetical)$",
        description="Options: new (default), alphabetical",
    )


class SkuUpdateSchema(BaseModel):
    sku_code: str | None = Field(
        None, min_length=3, max_length=20, description="The code of the product"
    )
    product_name: str | None = Field(
        None, min_length=3, max_length=100, description="The name of the product"
    )
    standard_unit_cost: Decimal | None = Field(
        None, gt=0, description="The standard unit cost of the product"
    )
    currency: str | None = Field(
        None,
        min_length=3,
        max_length=3,
        description="The currency of the product's cost",
    )
    weight_kg: Decimal | None = Field(
        None, gt=0, description="The weight of the product in kilograms"
    )
    locations: list[SkuLocationListItemSchema] | None = Field(
        None, description="The locations associated with the product"
    )


# STOCK MOVEMENT SCHEMAS
class StockMovementMixin:
    sku_code: str = Field(
        ..., min_length=3, max_length=20, description="The code of the product"
    )
    quantity: Decimal = Field(
        ..., description="The product quantity the adjustment to be applied."
    )
    reference_id: str | None = Field(
        None, description="An optional reference ID for the stock movement"
    )
    notes: str | None = Field(
        None, description="Optional notes about the stock movement"
    )


class StockMovementBaseSchema(BaseModel, StockMovementMixin):
    movement_type: MovementTypeEnum = Field(
        ..., description="The type of stock movement (e.g., 'IN', 'OUT')"
    )
    occurred_at: datetime | None = Field(
        None, description="The timestamp when the stock movement occurred"
    )

    model_config = ConfigDict(from_attributes=True)


class StockMovementTransferSchema(BaseModel, StockMovementMixin):
    source_location_code: str = Field(
        ...,
        min_length=6,
        max_length=100,
        description=(
            "The code of the location the product to be moved from (e.g. 'A01-001-001')."
        ),
    )
    target_location_code: str = Field(
        ...,
        min_length=6,
        max_length=100,
        description=(
            "The code of the location the product to be moved to (e.g. 'A01-001-001')."
        ),
    )

    model_config = ConfigDict(from_attributes=True)


class StockMovementAdjustmentSchema(BaseModel, StockMovementMixin):
    location_code: str | None = Field(
        None, description="Optional location code the product to be moved to"
    )


class StockMovementViewSchema(StockMovementBaseSchema):
    id: int = Field(..., description="The unique identifier for the stock movement")
    occurred_at: datetime = Field(
        ..., description="The timestamp when the stock movement was created"
    )


class StockMovementRetrieveBaseSchema(BaseModel):
    stock_movement: StockMovementViewSchema
    anomalies: list["AnomalyListItemSchema"] = []

    model_config = ConfigDict(from_attributes=True)


class StockMovementTransferRetrieveSchema(StockMovementRetrieveBaseSchema):
    source_location_code: str
    target_location_code: str

    model_config = ConfigDict(from_attributes=True)


class StockMovementAdjustmentRetrieveSchema(StockMovementRetrieveBaseSchema):
    sku_location: SkuLocationListItemSchema | None = None


# INVOICE LINE SCHEMAS
class InvoiceLineMixin:
    sku_code: str = Field(
        ..., min_length=3, max_length=20, description="The code of the product"
    )
    invoiced_unit_cost: Decimal = Field(..., gt=0, description="The unit cost invoiced")


class InvoiceLineBaseSchema(BaseModel):
    invoice_id: str = Field(
        ..., min_length=1, max_length=100, description="The ID of the invoice"
    )
    supplier_name: str | None = Field(
        None, max_length=255, description="The name of the supplier"
    )
    invoice_date: date = Field(..., description="The date of the invoice")
    invoiced_qty: Decimal = Field(..., gt=0, description="The quantity invoiced")

    model_config = ConfigDict(from_attributes=True)


class InvoiceLineUpdateSchema(BaseModel):
    invoice_id: str | None = Field(
        None, min_length=1, max_length=100, description="The ID of the invoice"
    )
    supplier_name: str | None = Field(
        None, max_length=255, description="The name of the supplier"
    )
    sku_code: str | None = Field(
        None, min_length=3, max_length=20, description="The code of the product"
    )
    invoiced_qty: Decimal | None = Field(
        None, gt=0, description="The quantity invoiced"
    )
    invoiced_unit_cost: Decimal | None = Field(
        None, gt=0, description="The unit cost invoiced"
    )
    invoice_date: date | None = Field(None, description="The date of the invoice")


class InvoiceLineListItemSchema(InvoiceLineBaseSchema, InvoiceLineMixin):
    id: int = Field(..., description="The unique identifier for the invoice line")


class InvoiceLineListViewSchema(PaginatedResponse[InvoiceLineListItemSchema]):
    pass


# RECONCILIATION RUN SCHEMAS
class ReconciliationRunBaseSchema(BaseModel):
    period_start: date = Field(
        ..., description="The start date of the reconciliation period"
    )
    period_end: date = Field(
        ..., description="The end date of the reconciliation period"
    )
    tolerance_pct: Decimal = Field(
        ...,
        ge=Decimal("0"),
        le=Decimal("100"),
        description="The tolerance percentage for discrepancies (e.g. 5.0 = 5%)",
    )

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def validate_run_period(self) -> "ReconciliationRunBaseSchema":
        if (
            self.period_start
            and self.period_end
            and self.period_end < self.period_start
        ):
            raise ValueError("period_end must be after period_start")

        return self


class ReconciliationRunListViewSchema(ReconciliationRunBaseSchema):
    id: int = Field(..., description="The unique identifier for the reconciliation run")
    created_at: datetime = Field(
        ..., description="The timestamp when the reconciliation run was created"
    )
    anomalies_found: int = Field(
        ...,
        ge=0,
        description="The total number of anomalies found during the reconciliation run",
    )


class ReconciliationRunViewSchema(ReconciliationRunListViewSchema):
    total_skus_checked: int = Field(
        ...,
        ge=0,
        description="The total number of SKUs checked during the reconciliation run",
    )
    anomalies: list["AnomalyViewSchema"] = Field(
        ..., description="The list of anomalies found during the reconciliation run"
    )


# ANOMALY SCHEMAS
class AnomalyBaseSchema(BaseModel):
    sku_code: str = Field(
        ..., min_length=3, max_length=64, description="The code of the product"
    )

    model_config = ConfigDict(from_attributes=True)


class AnomalyListItemSchema(AnomalyBaseSchema):
    id: int = Field(..., description="The unique identifier for the anomaly")
    created_at: datetime = Field(..., description="The creation date")


class AnomalyFilterParams(FilterParams):
    sku_code: str | None = Field(
        None, description="Search by SKU code (e.g. '?sku_code=SL1234567890')"
    )
    anomaly_type: AnomalyTypeEnum | None = Field(
        None,
        description=(
            "Filter by anomaly type (e.g. '?anomaly_type=missing_stock'). "
            "Options: orphan_sku, missing_stock, surplus_stock, overbilled, "
            "underbilled, overweight, underweight, name_mismatch, "
            "negative_stock, currency_mismatch."
        ),
    )
    severity: SeverityEnum | None = Field(
        None,
        description="Filter by severity level (e.g. '?severity=medium'). Options: low, medium, high.",
    )
    reconciled: bool | None = Field(
        None,
        description=(
            "Filter by reconciliation status (e.g. '?reconciled=true' for reconciled "
            "anomalies, '?reconciled=false' for unreconciled anomalies). "
            "Omit to return all anomalies."
        ),
    )
    sort_by: str = Field(
        "new",
        pattern="^(new|old|asc_severity|desc_severity)$",
        description="Sort order: new (default), old, asc_severity, desc_severity",
    )


class AnomalyListViewSchema(PaginatedResponse[AnomalyListItemSchema]):
    pass


class AnomalyViewSchema(AnomalyListItemSchema):
    anomaly_type: AnomalyTypeEnum = Field(
        ..., description="The type of anomaly (e.g., 'orphan_sku', 'missing_stock')"
    )
    severity: SeverityEnum = Field(
        ..., description="The severity of the anomaly (e.g., 'low', 'medium', 'high')"
    )
    expected_value: Decimal | None = Field(
        None, description="The expected value for the SKU"
    )
    actual_value: Decimal | None = Field(
        None, description="The actual value for the SKU"
    )
    variance_value_eur: Decimal | None = Field(
        None, description="The variance value in EUR for the SKU"
    )
    details: str | None = Field(
        None, description="Additional details about the anomaly"
    )
    # run: ReconciliationRunViewSchema | None = Field(
    #     None, description="The related ReconciliationRun (if the anomaly is reconciled)"
    # )


class GoodsReceivedSchema(SkuCreateSchema, InvoiceLineBaseSchema):
    reference_id: str | None = Field(
        None,
        max_length=100,
        description="An optional reference ID for the goods received",
    )
    notes: str | None = Field(
        None, description="Optional notes about the goods received"
    )


class GoodReceivedRetrieveSchema(BaseModel):
    sku: SkuListItemSchema
    invoice: InvoiceLineListItemSchema
    anomalies: list[AnomalyViewSchema]


class GoodsDispatchSchema(BaseModel):
    sku_code: str = Field(
        ..., min_length=3, max_length=20, description="The code of the product"
    )
    quantity: Decimal = Field(
        ..., gt=0, description="Quantity of the product to be dispatched"
    )
    reference_id: str | None = Field(
        None,
        max_length=100,
        description="An optional reference ID for the goods to be dispatched",
    )
    notes: str | None = Field(
        None, description="Notes to be added to a StockMovement instance (optional)"
    )

    model_config = ConfigDict(from_attributes=True)


class GoodsDispatchRetrieveSchema(BaseModel):
    sku: SkuListItemSchema
    pick_from: list[tuple[str, Decimal]]
    total_quantity: Decimal
    stock_movement: StockMovementViewSchema

    model_config = ConfigDict(from_attributes=True)


ReconciliationRunViewSchema.model_rebuild()
