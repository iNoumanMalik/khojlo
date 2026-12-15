"""Delete Kai chats that are older than the retention period (`KAI_RETENTION_DAYS`, 30).

    python -m app.jobs.kai_purge

The privacy policy promises that Kai chats are kept for 30 days. Chats older than that are
already hidden by the app; this job removes them for real. Safe to run repeatedly, e.g. from
a daily cron job. Users can also clear a chat any time, and deleting an account removes it.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone

from app.core.database import SessionLocal
from app.services.kai.service import purge_old


def main(argv: list[str]) -> None:
    db = SessionLocal()
    try:
        messages, conversations = purge_old(db, datetime.now(timezone.utc))
    finally:
        db.close()
    print(f"Deleted {messages} Kai message(s) in {conversations} old conversation(s).")


if __name__ == "__main__":
    main(sys.argv[1:])
