"""Idempotent SQLite Sandbox Reset & APScheduler background job.

Ensures `demo.prescriba.net` remains clean and populated with realistic synthetic
clinical data even when public visitors modify or delete records.
"""
from __future__ import annotations

from datetime import datetime, timezone
import logging
import threading
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask

from ..extensions import db
from .mail import sandbox_outbox
from .storage import default_storage

logger = logging.getLogger(__name__)

_RESET_LOCK = threading.Lock()
_LAST_SEEDED_AT: Optional[datetime] = None
_SCHEDULER: Optional[BackgroundScheduler] = None


def mark_seeded_now() -> None:
    global _LAST_SEEDED_AT
    _LAST_SEEDED_AT = datetime.now(timezone.utc)


def get_last_seed_iso() -> Optional[str]:
    return _LAST_SEEDED_AT.isoformat() if _LAST_SEEDED_AT else None


def reset_sandbox_database(app: Flask) -> dict[str, str]:
    """Drop, recreate, and deterministically re-seed the ephemeral SQLite sandbox."""
    from ..demo_seed.seeder import seed_demo_data

    with _RESET_LOCK:
        with app.app_context():
            db.session.remove()
            db.drop_all()
            db.create_all()
            default_storage.clear()
            sandbox_outbox.clear()
            summary = seed_demo_data()
            mark_seeded_now()
            logger.info("Sandbox database reset completed: %s", summary)
            return summary


def start_sandbox_reset_scheduler(app: Flask, interval_hours: int = 4) -> None:
    """Attach a single background scheduler (safe under Gunicorn `-w 1 --threads 4`)."""
    global _SCHEDULER
    if _SCHEDULER is not None and _SCHEDULER.running:
        return
    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(
        func=lambda: reset_sandbox_database(app),
        trigger="interval",
        hours=max(1, int(interval_hours)),
        id="prescriba_sandbox_auto_reset",
        replace_existing=True,
    )
    scheduler.start()
    _SCHEDULER = scheduler
    logger.info("Sandbox auto-reset scheduler started (every %dh)", interval_hours)
