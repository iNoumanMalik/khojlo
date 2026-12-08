"""Delete in-app activity older than 90 days (Module 10, SEC-11).

    python -m app.jobs.activity_purge

The privacy policy promises that taps, time on a page and the other feed signals are kept
for 90 days. Safe to run repeatedly, e.g. from a daily cron job. Users can also clear their
activity any time, and deleting an account removes it.
"""
from __future__ import annotations

from app.core.database import SessionLocal
from app.services.recs.events import RETENTION_DAYS, purge_old


def main() -> None:
    db = SessionLocal()
    try:
        deleted = purge_old(db)
    finally:
        db.close()
    print(f"Deleted {deleted} activity event(s) older than {RETENTION_DAYS} days.")


if __name__ == "__main__":
    main()
