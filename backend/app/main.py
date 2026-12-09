import secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.team import router as team_router
from app.api.v1.endpoints.stores import router as stores_router
from app.api.v1.endpoints.salla_connections import router as salla_connections_router
from app.api.v1.endpoints.audit_logs import router as audit_logs_router
from app.api.v1.endpoints.operations import router as operations_router
from app.api.v1.endpoints.webhooks import router as webhooks_router
from app.api.v1.endpoints.sync import router as sync_router
from app.api.v1.endpoints.analytics import router as analytics_router
from app.api.v1.endpoints.inventory import router as inventory_router
from app.api.v1.endpoints.products import router as products_router
from app.api.v1.endpoints.orders import router as orders_router
from app.api.v1.endpoints.customers import router as customers_router
from app.api.v1.endpoints.agent import router as agent_router
from app.api.v1.endpoints.api_keys import router as api_keys_router
from app.api.v1.endpoints.marketing import router as marketing_router
from app.core.config import settings
from app.core.database import engine


app = FastAPI(
    title=settings.app_name,
    description="Centralized management API for multiple Salla stores",
    version="1.0.0",
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(team_router, prefix="/api/v1")
app.include_router(stores_router, prefix="/api/v1")
app.include_router(salla_connections_router, prefix="/api/v1")
app.include_router(audit_logs_router, prefix="/api/v1")
app.include_router(operations_router, prefix="/api/v1")
app.include_router(webhooks_router, prefix="/api/v1")
app.include_router(sync_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(inventory_router, prefix="/api/v1")
app.include_router(products_router, prefix="/api/v1")
app.include_router(orders_router, prefix="/api/v1")
app.include_router(customers_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(api_keys_router, prefix="/api/v1")
app.include_router(marketing_router, prefix="/api/v1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)


def verify_api_key(x_api_key: str = Header(...)) -> bool:
    """Separate service-to-service authentication for trusted integrations."""
    expected_key = settings.api_key.get_secret_value()
    if not secrets.compare_digest(x_api_key, expected_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
    return True


@app.get("/")
def home() -> dict[str, str]:
    return {
        "application": settings.app_name,
        "status": "running",
        "version": app.version,
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.get("/api/v1/status")
def status(auth: bool = Depends(verify_api_key)) -> dict[str, str]:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database_status = "connected"
    except SQLAlchemyError:
        database_status = "unavailable"

    return {
        "application": settings.app_name,
        "api": "online",
        "database": database_status,
    }


@app.get("/api/v1/agent/ping")
def agent_ping(auth: bool = Depends(verify_api_key)) -> dict[str, object]:
    return {
        "success": True,
        "message": "n8n agent connected to Salla Manager API",
    }
