from fastapi import FastAPI
from sqlalchemy import text
from app.core.config import settings
from app.core.db import engine

from app.routes.inventory import router as inventory_router
from app.routes.reconciliation import router as reconciliation_router

app = FastAPI(
    title=settings.APP_NAME,
    description="Three-way inventory & invoice reconciliation API with audit trails.",
    version="0.1.0",
)


@app.get("/health", tags=["system"])
async def health_check():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


app.include_router(inventory_router)
app.include_router(reconciliation_router)
