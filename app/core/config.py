from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "StockGuard Audit API"
    database_url: str
    default_cost_tolerance_pct: float = 0.05

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
