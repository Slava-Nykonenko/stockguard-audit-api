from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "StockGuard Audit API"
    DATABASE_URL: str
    DEFAULT_COST_TOLERANCE_PCT: Decimal = Decimal("0.05")
    RECONCILIATION_COST_TOLERANCE_PCT: Decimal = Decimal("5.00")
    RECEIPT_WEIGHT_TOLERANCE_PCT: Decimal = Decimal("2.00")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
