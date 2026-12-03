
import os
import secrets

from fastapi import FastAPI, Header, HTTPException, Depends
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


APP_NAME = os.getenv("APP_NAME", "Salla Manager API")
API_KEY = os.environ["API_KEY"]
DATABASE_URL = os.environ["DATABASE_URL"]

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)

app = FastAPI(
    title=APP_NAME,
    description="Standalone Salla management API for n8n AI agents",
    version="1.0.0"
)


def verify_api_key(
    x_api_key: str = Header(...)
):
    if not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(
            status_code=401,
            detail="Invalid API key"
        )

    return True


@app.get("/")
def home():
    return {
        "application": APP_NAME,
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/api/v1/status")
def status(auth: bool = Depends(verify_api_key)):

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        database_status = "connected"

    except SQLAlchemyError:
        database_status = "unavailable"

    return {
        "application": APP_NAME,
        "api": "online",
        "database": database_status
    }


@app.get("/api/v1/agent/ping")
def agent_ping(auth: bool = Depends(verify_api_key)):
    return {
        "success": True,
        "message": "n8n agent connected to Salla Manager API"
    }
