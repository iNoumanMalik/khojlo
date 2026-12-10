"""Delete what Khojlo only keeps for a while (Module 10 and Module 8; SEC-11 to SEC-13).

    python -m app.jobs.activity_purge

The privacy policy promises that taps, time on a page and the other feed signals are kept
for 90 days, and so are check-ins. Records of removed listings are kept for a year. Safe to
run repeatedly, e.g. from a daily cron job. Users can also clear their activity any time, and
deleting an account removes it.
"""
from __future__ import annotations

from app.core.database import SessionLocal
from app.services import check_in_service, tombstone_service
from app.services.recs.events import RETENTION_DAYS, purge_old


def main() -> None:
    db = SessionLocal()
    try:
        deleted = purge_old(db)
        visits = check_in_service.purge_old(db)
        listings = tombstone_service.purge_old(db)
    finally:
        db.close()
    print(f"Deleted {deleted} activity event(s) and {visits} check-in(s) older than "
          f"{RETENTION_DAYS} days, and {listings} record(s) of listings removed over a year ago.")


if __name__ == "__main__":
    main()
