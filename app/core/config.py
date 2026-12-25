from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "StockGuard Audit API"
    database_url: str
    DEFAULT_COST_TOLERANCE_PCT: Decimal = Decimal("0.05")
    RECONCILIATION_COST_TOLERANCE_PCT: Decimal = Decimal("5.00")
    RECEIPT_WEIGHT_TOLERANCE_PCT: Decimal = Decimal("2.00")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
