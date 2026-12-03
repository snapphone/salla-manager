"""Run durable Salla sync jobs.

Run one job: python -m app.sync_worker --once
Run continuously: python -m app.sync_worker
"""
import argparse
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import or_, select

from app.core.database import SessionLocal
from app.models import SyncJob, SyncLog
from app.services.salla_sync import run_sync_job


STALE_AFTER = timedelta(hours=6)


def process_one() -> bool:
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        job = db.scalar(
            select(SyncJob)
            .where(or_(
                (SyncJob.status == "queued") & (SyncJob.scheduled_at <= now),
                (SyncJob.status == "running") & (SyncJob.started_at < now - STALE_AFTER),
            ))
            .order_by(SyncJob.scheduled_at.asc(), SyncJob.created_at.asc())
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job is None:
            return False
        job.status = "running"
        job.attempts += 1
        if job.attempts > 1:
            job.records_processed = 0
            job.cursor = {}
        job.started_at = now
        job.finished_at = None
        job.error_message = None
        db.add(SyncLog(
            store_id=job.store_id,
            job_id=job.id,
            level="info",
            message="Synchronization attempt started",
            details={"attempt": job.attempts},
        ))
        db.commit()
        job_id = job.id

    with SessionLocal() as db:
        job = db.get(SyncJob, job_id)
        if job is None:
            return True
        try:
            run_sync_job(db, job)
            db.refresh(job)
            job.status = "completed"
            job.finished_at = datetime.now(timezone.utc)
            job.error_message = None
            db.add(SyncLog(
                store_id=job.store_id,
                job_id=job.id,
                level="info",
                message="Synchronization completed",
                details={"records_processed": job.records_processed},
            ))
            db.commit()
        except Exception as exc:
            db.rollback()
            job = db.get(SyncJob, job_id)
            if job is None:
                return True
            if isinstance(exc, HTTPException):
                safe_error = str(exc.detail)[:400]
            elif isinstance(exc, (ValueError, RuntimeError)):
                safe_error = str(exc)[:400]
            else:
                safe_error = f"Unexpected synchronization error ({type(exc).__name__})"
            retryable = not isinstance(exc, ValueError)
            if isinstance(exc, HTTPException):
                retryable = exc.status_code in {408, 425, 429, 500, 502, 503, 504}
            retry = retryable and job.attempts < job.max_attempts
            job.status = "queued" if retry else "failed"
            job.error_message = safe_error
            job.finished_at = None if retry else datetime.now(timezone.utc)
            if retry:
                delay = min(60, 2 ** min(job.attempts, 6))
                job.scheduled_at = datetime.now(timezone.utc) + timedelta(minutes=delay)
            db.add(SyncLog(
                store_id=job.store_id,
                job_id=job.id,
                level="warning" if retry else "error",
                message="Synchronization attempt failed",
                details={"error": safe_error, "retry_scheduled": retry},
            ))
            db.commit()
    return True


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.sync_worker")
    parser.add_argument("--once", action="store_true", help="Process at most one job and exit")
    parser.add_argument("--poll-seconds", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.poll_seconds <= 300:
        parser.error("--poll-seconds must be between 1 and 300")
    if args.once:
        process_one()
        return 0
    while True:
        if not process_one():
            time.sleep(args.poll_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
