"""Queries PostgreSQL refuses but SQLite, which the tests run on, accepts."""
from sqlalchemy import event

from app.models.business import BusinessProfile
from app.models.engagement import SavedBusiness, SavedList
from app.models.user import User
from app.services.notification_service import users_who_saved
from tests.conftest import TestingSessionLocal, engine


def test_savers_are_found_once_without_distinct():
    """PostgreSQL has no equality for JSON, so DISTINCT over whole users crashes there. It
    broke adding an offer, and Home whenever a scheduled offer went live."""
    seen = []

    def note(conn, cursor, statement, *_):
        seen.append(statement)

    with TestingSessionLocal() as db:
        owner, saver = (User(email=f"{n}@khojlo.app", full_name=n, hashed_password="x")
                        for n in ("owner", "saver"))
        db.add_all([owner, saver])
        db.flush()
        shop = BusinessProfile(name="Shop", owner_id=owner.id)
        lists = [SavedList(user_id=saver.id, name=n) for n in ("One", "Two")]
        mine = SavedList(user_id=owner.id, name="Mine")
        db.add_all([shop, mine, *lists])
        db.flush()
        db.add_all([SavedBusiness(list_id=x.id, business_id=shop.id) for x in (*lists, mine)])
        db.flush()
        event.listen(engine, "before_cursor_execute", note)
        try:
            found = users_who_saved(db, shop)
        finally:
            event.remove(engine, "before_cursor_execute", note)
    assert [u.email for u in found] == ["saver@khojlo.app"]  # in two lists, told once
    assert not any("DISTINCT" in s for s in seen)
