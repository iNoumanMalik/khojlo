"""Fixes for docs/testing_guide/23_BUGS_AND_GAPS.md (B02–B15), 17 Dec 2026."""
from datetime import datetime, timedelta, timezone

import pytest

from app.core import database
from app.core.config import settings
from app.models.business import BusinessProfile
from app.models.engagement import BusinessView
from app.models.user import User
from app.services import moderation_rules as rules
from app.services.business_service import ANON_VIEWS_PER_DAY, view_points
from app.services.geocoding import OsmGeocoder
from app.services.kai.service import _ungrounded
from tests.conftest import TestingSessionLocal, auth, register
from tests.moderation_support import P, complete_business, make_user
from tests.test_chat import open_chat, send
from tests.test_maps import NOMINATIM_F7, FakeSession


@pytest.fixture
def owner(client):
    return make_user(client, "owner@khojlo.app", role="business_owner", name="Sara Owner")


@pytest.fixture
def business(client, owner):
    return complete_business(client, owner)


@pytest.fixture
def ali(client):
    return make_user(client, "ali@khojlo.app", name="Ali Raza")


def set_business(business_id: int, **fields) -> None:
    db = TestingSessionLocal()
    b = db.get(BusinessProfile, business_id)
    for k, v in fields.items():
        setattr(b, k, v)
    db.commit()
    db.close()


NOW = datetime.now(timezone.utc)


# ─────────────── B02: Trending counts people, not page loads ───────────────
def test_trending_counts_each_person_once_a_day_and_never_the_owner(client, owner, business, ali):
    b = business["id"]
    for _ in range(5):
        client.get(f"{P}/businesses/{b}", headers=ali)   # one person, five times
        client.get(f"{P}/businesses/{b}", headers=owner)  # the owner's own visits
    db = TestingSessionLocal()
    try:
        owner_id = db.query(User).filter(User.email == "owner@khojlo.app").one().id
        assert db.query(BusinessView).filter(BusinessView.viewer_id == owner_id).count() == 0
        assert view_points(db, NOW - timedelta(days=1)) == {b: 1}
    finally:
        db.close()


def test_signed_out_views_are_capped_per_day(client, business):
    b = business["id"]
    for _ in range(80):
        client.get(f"{P}/businesses/{b}")
    db = TestingSessionLocal()
    try:
        assert view_points(db, NOW - timedelta(days=1)) == {b: ANON_VIEWS_PER_DAY}
        # The owner's chart still sees every one.
        assert db.get(BusinessProfile, b).view_count == 80
    finally:
        db.close()


# ─────────────── B03, B04, B06: a suspended or held place is gone ───────────────
def test_no_messages_with_a_suspended_business(client, owner, business, ali):
    chat = open_chat(client, ali, business["id"])
    assert send(client, ali, chat["id"]).status_code in (200, 201)
    set_business(business["id"], suspended_at=NOW)
    r = send(client, ali, chat["id"], "Hello again?")
    assert r.status_code in (403, 409), r.text
    assert "isn’t on Khojlo" in r.json()["detail"]
    assert send(client, owner, chat["id"], "Still here").status_code in (403, 409)


@pytest.mark.parametrize("field", ["held_at", "suspended_at"])
def test_a_hidden_place_cant_be_saved_and_leaves_saved(client, owner, business, ali, field):
    b = business["id"]
    assert client.post(f"{P}/businesses/{b}/save", headers=ali, json={}).status_code == 200
    set_business(b, **{field: NOW})

    assert client.post(f"{P}/businesses/{b}/save", headers=ali, json={}).status_code == 404
    saved = client.get(f"{P}/users/me/saved", headers=ali).json()
    assert all(not lst["businesses"] for lst in saved)
    assert all(lst["count"] == 0 for lst in saved)
    # The owner can still save their own.
    assert client.post(f"{P}/businesses/{b}/save", headers=owner, json={}).status_code == 200


# ─────────────── B05: a new password signs out old devices ───────────────
def _reset(client, sent_emails, email, new_password):
    client.post(f"{P}/auth/password/forgot", json={"email": email})
    code = [c for p, to, c in sent_emails if p == "reset_password" and to == email][-1]
    token = client.post(f"{P}/auth/password/forgot/verify",
                        json={"email": email, "code": code}).json()["reset_token"]
    r = client.post(f"{P}/auth/password/reset",
                    json={"reset_token": token, "new_password": new_password})
    assert r.status_code == 200, r.text
    return token


def test_a_new_password_signs_out_old_devices_and_the_reset_works_once(client, sent_emails):
    register(client, "reset@khojlo.app")
    old = client.post(f"{P}/auth/login",
                      json={"email": "reset@khojlo.app", "password": "password123"}).json()
    assert client.get(f"{P}/users/me", headers=auth(old["access_token"])).status_code == 200

    token = _reset(client, sent_emails, "reset@khojlo.app", "newpassword456")

    assert client.get(f"{P}/users/me", headers=auth(old["access_token"])).status_code == 401
    assert client.post(f"{P}/auth/refresh",
                       json={"refresh_token": old["refresh_token"]}).status_code == 401
    again = client.post(f"{P}/auth/password/reset",
                        json={"reset_token": token, "new_password": "thirdpassword789"})
    assert again.status_code == 401  # spent
    new = client.post(f"{P}/auth/login",
                      json={"email": "reset@khojlo.app", "password": "newpassword456"})
    assert new.status_code == 200
    assert client.get(f"{P}/users/me", headers=auth(new.json()["access_token"])).status_code == 200


# ─────────────── B07: "forgot password" doesn't say who has an account ───────────────
def test_forgot_password_answers_the_same_while_waiting(client):
    register(client, "known@khojlo.app")
    first = client.post(f"{P}/auth/password/forgot", json={"email": "known@khojlo.app"})
    again = client.post(f"{P}/auth/password/forgot", json={"email": "known@khojlo.app"})
    unknown = client.post(f"{P}/auth/password/forgot", json={"email": "nobody@khojlo.app"})
    assert first.status_code == again.status_code == unknown.status_code == 200
    assert again.json() == unknown.json()


# ─────────────── B08: a price range isn't a phone number ───────────────
@pytest.mark.parametrize("text", [
    "Stitching costs Rs 1200 - 2500 [[3]].",
    "Most dishes are Rs 1,200–2,500 [[3]].",
    "Between Rs 500-900 a head [[3]].",
])
def test_kai_may_give_a_price_range(text):
    assert _ungrounded(text, {3}) is None


@pytest.mark.parametrize("text", [
    "Call them on 0300-1234567 [[3]].",
    "Their number is 0321-555 1234 [[3]].",
    "WhatsApp +92 300 1234567 [[3]].",
])
def test_kai_still_never_gives_a_phone_number(text):
    assert _ungrounded(text, {3}) is not None


# ─────────────── B09: search matches the start of a word ───────────────
def test_search_matches_word_starts_not_the_middle(client, owner):
    complete_business(client, owner, name="Paws & Claws", description="A vet clinic and pet shop.")
    complete_business(client, owner, name="Fresh Fold Laundry", phone="0300 2223344",
                      description="We wash duvets, curtains and carpets.", lat=33.70, lng=73.05)
    names = [b["name"] for b in client.get(f"{P}/search", params={"q": "vet"}).json()["items"]]
    assert names == ["Paws & Claws"]
    typing = client.get(f"{P}/search", params={"q": "laun"}).json()["items"]
    assert [b["name"] for b in typing] == ["Fresh Fold Laundry"]  # still finds as you type


# ─────────────── B11: the Authorize button in /docs ───────────────
def test_docs_authorize_points_at_the_form_sign_in(client):
    schemes = client.get("/openapi.json").json()["components"]["securitySchemes"]
    urls = {s["flows"]["password"]["tokenUrl"] for s in schemes.values()}
    assert urls == {"/api/v1/auth/login/form"}
    register(client, "docs@khojlo.app")
    r = client.post("/api/v1/auth/login/form",
                    data={"username": "docs@khojlo.app", "password": "password123"})
    assert r.status_code == 200 and r.json()["access_token"]


# ─────────────── B12: name-calling in Roman Urdu ───────────────
@pytest.mark.parametrize("text", ["bakwas and bewakoof staff", "the owner is a kameena",
                                  "ullu ka patha manager", "the staff were idiots"])
def test_name_calling_is_flagged(text):
    assert "name_calling" in {h.rule for h in rules.scan_text(text)}


@pytest.mark.parametrize("text", ["bakwas khana, rude staff", "Kamini's bakery is great",
                                  "The jalebi was stale"])
def test_an_honest_complaint_is_not_name_calling(text):
    assert "name_calling" not in {h.rule for h in rules.scan_text(text)}


# ─────────────── B13: a busy address server ───────────────
class _NominatimDown(FakeSession):
    def get(self, url, params, timeout, headers=None):
        if "nominatim" in url:
            self.urls.append(url)
            response = type("R", (), {"status_code": 503, "json": lambda self: {}})
            return response()
        return super().get(url, params, timeout, headers)


def test_pin_lookup_falls_back_when_nominatim_is_busy():
    photon = {"features": [{"properties": {"name": "Jinnah Super", "street": "Jinnah Avenue",
                                           "city": "Islamabad", "countrycode": "PK"},
                            "geometry": {"coordinates": [73.05, 33.72]}}]}
    session = _NominatimDown(photon)
    place = OsmGeocoder(user_agent="Khojlo-test", session=session).reverse(33.72, 73.05)
    assert place is not None and "Islamabad" in place.label
    assert any("photon" in u for u in session.urls)
    assert NOMINATIM_F7  # the normal path is covered in test_maps.py


# ─────────────── B14: a bigger connection pool ───────────────
def test_the_pool_is_sized_from_settings():
    opts = database._pool_options("postgresql+psycopg2://localhost/khojlo")
    assert opts == {"pool_size": settings.DB_POOL_SIZE, "max_overflow": settings.DB_MAX_OVERFLOW,
                    "pool_timeout": settings.DB_POOL_TIMEOUT}
    assert settings.DB_POOL_SIZE + settings.DB_MAX_OVERFLOW >= 40  # one per worker thread
    assert database._pool_options("sqlite://") == {}


# ─────────────── B15: owners edit services after registering ───────────────
def test_owner_replaces_services_and_they_are_searchable(client, owner, business, ali):
    b = business["id"]
    r = client.put(f"{P}/businesses/{b}/services", headers=owner, json={"services": [
        {"name": "Flat white", "price": "Rs 650", "price_amount": 650},
        {"name": "Croissant", "price": "", "price_amount": None},
    ]})
    assert r.status_code == 200, r.text
    assert [s["name"] for s in r.json()["services"]] == ["Flat white", "Croissant"]
    found = client.get(f"{P}/search", params={"q": "croissant"}).json()["items"]
    assert [x["id"] for x in found] == [b]

    cleared = client.put(f"{P}/businesses/{b}/services", headers=owner, json={"services": []})
    assert cleared.json()["services"] == []
    assert client.put(f"{P}/businesses/{b}/services", headers=ali,
                      json={"services": []}).status_code in (403, 404)


def test_service_names_are_moderated(client, owner, business):
    b = business["id"]
    client.put(f"{P}/businesses/{b}/services", headers=owner,
               json={"services": [{"name": "Send advance on JazzCash first"}]})
    db = TestingSessionLocal()
    try:
        from app.models.moderation import ModerationFlag
        flagged = {f.rule for f in db.query(ModerationFlag).filter(ModerationFlag.target_id == b)}
    finally:
        db.close()
    assert "advance_payment" in flagged
