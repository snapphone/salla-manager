"""Store-scoped synchronization job API."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import Store, StoreConnection, SyncJob, SyncLog, User
from app.services.authorization import require_store_permission

router = APIRouter(prefix="/stores/{store_id}/sync-jobs", tags=["synchronization"])

_PERMISSION_BY_TYPE = {
    "products": ("products.read",),
    "inventory": ("inventory.read",),
    "customers": ("customers.read",),
    "orders": ("orders.read",),
    "all": ("products.read", "inventory.read", "customers.read", "orders.read"),
}


class SyncJobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_type: Literal["products", "inventory", "customers", "orders", "all"] = "all"


def _job_dict(job: SyncJob) -> dict:
    return {
        "id": str(job.id),
        "store_id": str(job.store_id),
        "job_type": job.job_type,
        "status": job.status,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "records_processed": job.records_processed,
        "cursor": job.cursor,
        "error_message": job.error_message,
        "scheduled_at": job.scheduled_at.isoformat() if job.scheduled_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


def _authorize(db: Session, user: User, store_id: UUID, permission: str) -> None:
    require_store_permission(
        db, user=user, store_id=store_id, permission_key=permission
    )
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")


@router.post("", status_code=202)
def create_sync_job(
    store_id: UUID,
    body: SyncJobCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    for permission in _PERMISSION_BY_TYPE[body.job_type]:
        _authorize(db, user, store_id, permission)

    # Serialize enqueue operations per store and avoid duplicate active jobs.
    store = db.scalar(select(Store).where(Store.id == store_id).with_for_update())
    if store is None:
        raise HTTPException(status_code=404, detail="Store not found")
    connection = db.scalar(select(StoreConnection).where(
        StoreConnection.store_id == store_id,
        StoreConnection.provider == "salla",
    ))
    if connection is None or connection.status != "connected":
        raise HTTPException(status_code=409, detail="Store has no active Salla connection")
    active_types = ("all", body.job_type) if body.job_type != "all" else ("all",)
    active = db.scalar(select(SyncJob).where(
        SyncJob.store_id == store_id,
        SyncJob.job_type.in_(active_types),
        SyncJob.status.in_(("queued", "running")),
    ).order_by(SyncJob.created_at.desc()).limit(1))
    if active is not None:
        return {"job": _job_dict(active), "duplicate": True}

    job = SyncJob(
        store_id=store_id,
        job_type=body.job_type,
        status="queued",
        requested_by_user_id=user.id,
        max_attempts=5,
        records_processed=0,
        cursor={},
        scheduled_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"job": _job_dict(job), "duplicate": False}


@router.get("")
def list_sync_jobs(
    store_id: UUID,
    limit: int = 20,
    offset: int = 0,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not 1 <= limit <= 100 or not 0 <= offset <= 100000:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    _authorize(db, user, store_id, "stores.read")
    jobs = db.scalars(select(SyncJob).where(
        SyncJob.store_id == store_id
    ).order_by(SyncJob.created_at.desc(), SyncJob.id.desc()).offset(offset).limit(limit)).all()
    return {"items": [_job_dict(job) for job in jobs], "limit": limit, "offset": offset}


@router.get("/{job_id}")
def get_sync_job(
    store_id: UUID,
    job_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _authorize(db, user, store_id, "stores.read")
    job = db.scalar(select(SyncJob).where(
        SyncJob.store_id == store_id, SyncJob.id == job_id
    ))
    if job is None:
        raise HTTPException(status_code=404, detail="Synchronization job not found")
    logs = db.scalars(select(SyncLog).where(
        SyncLog.store_id == store_id, SyncLog.job_id == job_id
    ).order_by(SyncLog.created_at.asc(), SyncLog.id.asc()).limit(200)).all()
    return {
        "job": _job_dict(job),
        "logs": [{
            "id": str(log.id),
            "level": log.level,
            "message": log.message,
            "details": log.details,
            "created_at": log.created_at.isoformat(),
        } for log in logs],
    }
