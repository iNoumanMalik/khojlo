"""Work out every rating again (Module 8, BR-25).

    python -m app.jobs.rating_refresh

A review counts for more as its writer's account earns trust, and ratings are stored, so
run this daily (and once after deploying the trust-weighted rating). Safe to repeat.
"""
from __future__ import annotations

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.business import BusinessProfile
from app.services.review_service import refresh_rating


def run(db) -> int:
    """How many ratings changed."""
    changed = 0
    for b in db.scalars(select(BusinessProfile)):
        before = (b.rating, b.review_count)
        refresh_rating(db, b)
        changed += before != (b.rating, b.review_count)
    db.commit()
    return changed


def main() -> None:
    db = SessionLocal()
    try:
        changed = run(db)
    finally:
        db.close()
    print(f"Updated {changed} rating(s).")


if __name__ == "__main__":
    main()
