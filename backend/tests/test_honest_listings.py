"""Module 8 R2, stage 2: honest "New", reserved names, remembering removed listings, report
weight and reasons, and unchecked claims (SRS FR-19, FR-37, BR-24, BR-26, SEC-13)."""
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.jobs import activity_purge
from app.models.business import BusinessProfile
from app.models.moderation import BusinessReport
from app.models.tombstone import Tombstone, TombstoneReason
from app.models.user import User
from app.services import reserved_names, tombstone_service, trust_service
from app.services import owner_claims
from app.services.business_service import is_new_branch, is_new_business
from app.services.moderation_rules import LONG_AGO, _Views
from app.services.recs.scorer import fresh
from tests.conftest import TestingSessionLocal, auth, login, register
from tests.moderation_support import (
    P,
    business_row,
    complete_business,
    inbox_titles,
    make_admin,
    make_user,
    take_storefront,
    user_id,
    verification,
    verify_email,
)

NOW = datetime.now(timezone.utc)
TODAY = date.today()


def days_ago(n: int) -> str:
    return (TODAY - timedelta(days=n)).isoformat()


@pytest.fixture
def db():
    session = TestingSessionLocal()
    yield session
    session.close()


@pytest.fixture
def admin(client):
    return make_admin(client)


@pytest.fixture
def owner(client):
    return make_user(client, "owner@khojlo.app", role="business_owner", name="Sara Owner")


@pytest.fixture
def ali(client):
    return make_user(client, "ali@khojlo.app", name="Ali Raza")


def change(business_id: int, **fields) -> None:
    with TestingSessionLocal() as db:
        b = db.get(BusinessProfile, business_id)
        for key, value in fields.items():
            setattr(b, key, value)
        db.commit()


def page(client, business_id, headers=None) -> dict:
    r = client.get(f"{P}/businesses/{business_id}", headers=headers or {})
    assert r.status_code == 200, r.text
    return r.json()


def open_flags(client, admin) -> list[dict]:
    return client.get(f"{P}/admin/flags", headers=admin).json()["items"]


def resolve_flag(client, admin, flag, decision):
    r = client.post(f"{P}/admin/flags/{flag['id']}/resolve", headers=admin,
                    json={"decision": decision, "reason": "fake"})
    assert r.status_code == 200, r.text


def stones() -> list[Tombstone]:
    with TestingSessionLocal() as db:
        return list(db.scalars(select(Tombstone)))


# ─────────────── what counts as New ───────────────
@pytest.mark.parametrize(("fields", "new", "branch"), [
    ({}, True, False),
    ({"created_at": NOW - timedelta(days=31)}, False, False),
    ({"opened_on": TODAY - timedelta(days=20)}, True, False),
    ({"opened_on": TODAY - timedelta(days=200)}, False, False),
    ({"is_branch": True}, False, True),
    ({"is_branch": True, "opened_on": TODAY - timedelta(days=200)}, False, False),
    ({"new_revoked_at": NOW}, False, False),
    ({"is_branch": True, "new_revoked_at": NOW}, False, False),
    # A fresh opening date can't make an old listing New.
    ({"created_at": NOW - timedelta(days=31), "opened_on": TODAY}, False, False),
])
def test_new_means_new(fields, new, branch):
    b = BusinessProfile(**{"name": "A", "created_at": NOW - timedelta(days=2), **fields})
    assert (is_new_business(b, NOW), is_new_branch(b, NOW)) == (new, branch)
    assert (fresh(b, NOW) > 0) is new  # Home's boost


def test_the_five_places_agree(client, owner):
    """The badge, Home's headline, search's newest order and "Why am I seeing this?"."""
    old = complete_business(client, owner, name="Purana Tikka", opened_on=days_ago(3000))
    new = complete_business(client, owner, name="Naya Cafe", phone="0300 5556677",
                            opened_on=days_ago(3), lat=33.73)
    assert not page(client, old["id"])["is_new"] and page(client, new["id"])["is_new"]
    change(old["id"], created_at=NOW)  # it joined Khojlo last
    feed = client.get(f"{P}/feed").json()
    assert feed["headline"] == "1 hidden gem\nopened this week"
    found = client.get(f"{P}/search", params={"sort": "newest"}).json()
    assert [b["name"] for b in found["items"]] == ["Naya Cafe", "Purana Tikka"]
    assert [b["is_new"] for b in found["items"]] == [True, False]
    why = client.get(f"{P}/feed/why/{old['id']}", headers=owner).json()
    detail = next(f["detail"] for f in why["factors"] if f["key"] == "fresh")
    assert detail == "It isn't a new business"


def test_an_owner_can_say_when_it_opened_and_change_it(client, admin, owner):
    b = complete_business(client, owner, opened_on=days_ago(5))
    url = f"{P}/businesses/{b['id']}"
    assert client.patch(url, headers=owner, json={"opened_on": days_ago(9)}).json()["is_new"]
    edited = client.patch(url, headers=owner,
                          json={"opened_on": days_ago(400), "is_branch": True}).json()
    assert edited["opened_on"] == days_ago(400) and edited["is_branch"]
    assert not edited["is_new"] and not edited["is_new_branch"]
    assert open_flags(client, admin) == []
    r = client.patch(url, headers=owner, json={"opened_on": days_ago(-5)})
    assert r.status_code == 422 and "future" in r.json()["detail"]
    assert client.patch(url, headers=owner, json={"is_branch": None}).status_code == 200
    r = client.post(f"{P}/businesses", headers=owner,
                    json={"name": "Not Yet", "opened_on": days_ago(-5)})
    assert r.status_code == 422


def test_an_admin_can_take_new_away_and_give_it_back(client, admin, owner, ali):
    b = complete_business(client, owner)
    url = f"{P}/admin/businesses/{b['id']}/new"
    assert client.post(url, headers=ali, json={"allowed": False}).status_code == 403
    detail = client.post(url, headers=admin, json={"allowed": False, "note": "Old shop"}).json()
    assert not detail["is_new"] and detail["new_revoked_at"]
    assert detail["history"][0]["label"] == "Took “New” away"
    assert not page(client, b["id"])["is_new"]
    assert "Brew & Bloom no longer shows “New”" in inbox_titles(client, owner)
    detail = client.post(url, headers=admin, json={"allowed": True}).json()
    assert detail["is_new"] and detail["new_revoked_at"] is None


# ─────────────── reviews that give an old place away ───────────────
@pytest.mark.parametrize("text", [
    "Been eating here for years", "I have come here for the past 10 years",
    "Best nihari since childhood", "We came here 5 years ago", "Saalon se yahan aa rahe hain",
    "bachpan se yahi khate hain", "Serving the area since 2009", "ہم سالوں سے یہاں آتے ہیں",
])
def test_reviews_that_say_it_is_old(text):
    assert _Views(text).find(LONG_AGO)


@pytest.mark.parametrize("text", [
    "Opened last month and already great", "Best coffee in years", "Good for the kids",
    "Waited for 20 minutes", "Open since Monday",
])
def test_reviews_that_do_not(text):
    assert not _Views(text).find(LONG_AGO)


def test_such_a_review_flags_the_listing_and_upholding_takes_new_away(
        client, admin, owner, ali):
    b = complete_business(client, owner)
    r = client.post(f"{P}/businesses/{b['id']}/reviews", headers=ali, json={
        "pledge": True, "rating": 5, "comment": "Coming here for years, love it"})
    assert r.status_code == 201
    [flag] = open_flags(client, admin)
    assert (flag["rule"], flag["target_type"]) == ("not_new", "business")
    assert flag["uphold_label"] == "Take “New” away" and not flag["taken_down"]
    resolve_flag(client, admin, flag, "uphold")
    after = page(client, b["id"])  # still listed, and so is the review
    assert not after["is_new"] and after["review_count"] == 1
    assert business_row(b["id"]).suspended_at is None


def test_one_review_costs_a_business_neither_its_badge_nor_its_reach(
        client, admin, owner, ali, sent_emails, db):
    b = complete_business(client, owner)
    client.post(f"{P}/businesses/{b['id']}/reviews", headers=ali, json={
        "pledge": True, "rating": 1, "comment": "Open for years"})
    assert len(open_flags(client, admin)) == 1
    verify_email(client, owner, sent_emails)
    take_storefront(client, owner, b["id"])
    assert verification(client, owner, b["id"])["is_verified"]
    row = db.get(BusinessProfile, b["id"])
    assert trust_service.has_reach(db, row)


def test_an_old_listing_is_not_flagged_for_it(client, admin, owner, ali):
    b = complete_business(client, owner, opened_on=days_ago(900))
    client.post(f"{P}/businesses/{b['id']}/reviews", headers=ali, json={
        "pledge": True, "rating": 5, "comment": "Coming here for years"})
    assert open_flags(client, admin) == []


# ─────────────── reserved names ───────────────
@pytest.mark.parametrize("name", [
    "Khojlo Cafe", "Kh0jlo Store", "K h o j l o", "Khoj Lo Deals", "KHOJLOOO", "کھوج لو کیفے",
    "Chai Khana Official", "0fficial Outlet", "Verified Tailors",
])
def test_businesses_cannot_take_these_names(client, owner, name):
    r = client.post(f"{P}/businesses", headers=owner, json={"name": name})
    assert r.status_code == 422, name


@pytest.mark.parametrize("name", [
    "Office Supplies", "Admin & Sons", "IT Support Centre", "Khoj Cafe", "Verification Lab",
])
def test_ordinary_business_names_are_fine(name):
    assert reserved_names.business_name_problem(name) is None


@pytest.mark.parametrize("name", ["Khojlo Support", "Adm1n", "Official Ali", "V e r i f i e d"])
def test_people_cannot_take_these_names(client, name, ali):
    assert reserved_names.person_name_problem(name)
    r = client.patch(f"{P}/users/me", headers=ali, json={"full_name": name})
    assert r.status_code == 422


@pytest.mark.parametrize("name", ["Ali Raza", "Adnan", "Vera", "Sajid Officer", "Admir Khan"])
def test_ordinary_people_are_fine(name):
    assert reserved_names.person_name_problem(name) is None


def test_renaming_to_one_is_refused_but_an_old_one_can_stay(client, owner):
    b = complete_business(client, owner)
    url = f"{P}/businesses/{b['id']}"
    assert client.patch(url, headers=owner, json={"name": "Khojlo HQ"}).status_code == 422
    assert business_row(b["id"]).name == "Brew & Bloom"
    change(b["id"], name="Official Brews")  # from before the rule
    assert client.patch(url, headers=owner, json={"name": "Official Brews", "tagline": "Hi"}
                        ).status_code == 200


def test_signing_up_with_one(client, admin, monkeypatch, db):
    r = register_with(client, "Khojlo Team")
    assert r.status_code == 422 and "Khojlo" in r.json()["detail"]
    claims = {"sub": "g-1", "email": "team@khojlo.app", "name": "Khojlo Support"}
    monkeypatch.setattr("app.api.auth.verify_google_id_token", lambda _: claims)
    assert client.post(f"{P}/auth/google", json={"id_token": "x"}).status_code == 200
    user = db.scalar(select(User).where(User.google_id == "g-1"))
    assert user.full_name == "Khojlo user"
    # Admins may.
    assert client.patch(f"{P}/users/me", headers=admin, json={"full_name": "Khojlo Admin"}
                        ).status_code == 200


def register_with(client, name):
    from app.core.privacy import PRIVACY_POLICY_VERSION

    return client.post(f"{P}/auth/register", json={
        "full_name": name, "email": "someone@khojlo.app", "password": "password123",
        "privacy_policy_version": PRIVACY_POLICY_VERSION})


# ─────────────── remembering removed listings (SEC-13) ───────────────
def delete(client, owner, business_id) -> None:
    assert client.delete(f"{P}/businesses/{business_id}", headers=owner).status_code == 204


def bad_listing(client, owner, **extra) -> dict:
    b = complete_business(client, owner, **extra)
    change(b["id"], rating=2.1, review_count=14, created_at=NOW - timedelta(days=60))
    return b


def test_deleting_a_bad_listing_and_adding_it_again(client, admin, owner):
    b = bad_listing(client, owner)
    delete(client, owner, b["id"])
    again = complete_business(client, owner, name="Totally Different")  # same phone
    assert not again["is_new"] and again["held_reason"] == ""
    [flag] = open_flags(client, admin)
    assert flag["rule"] == "listed_before" and flag["label"] == "relisted"
    assert "“Brew & Bloom”" in flag["detail"] and "2.1★ from 14 reviews" in flag["detail"]
    # Editing doesn't clear it.
    client.patch(f"{P}/businesses/{again['id']}", headers=owner, json={"phone": "0321 9998877"})
    assert [f["rule"] for f in open_flags(client, admin)] == ["listed_before"]
    # It wasn't: the admin dismisses it, and it's New again.
    resolve_flag(client, admin, flag, "dismiss")
    assert page(client, again["id"])["is_new"]


def test_keeping_it_not_new_does_not_suspend_it(client, admin, owner):
    b = bad_listing(client, owner)
    delete(client, owner, b["id"])
    again = complete_business(client, owner)
    [flag] = open_flags(client, admin)
    resolve_flag(client, admin, flag, "uphold")
    assert not page(client, again["id"])["is_new"]


@pytest.mark.parametrize(("extra", "matches"), [
    ({"phone": "+92 300 1112233"}, True),  # the same number, written another way
    ({"phone": "0333 1112233", "name": "Brew and Bloom"}, True),  # a similar name next door
    ({"phone": None, "name": "Brew & Bl00m", "lat": 33.7222}, True),
    ({"phone": "0333 1112233", "name": "Zilli Tailors"}, False),
    ({"phone": "0333 1112233", "lat": 33.75}, False),  # the same name, 3 km away
    ({"phone": None, "lat": None, "lng": None}, False),
])
def test_what_counts_as_the_same_listing(client, owner, extra, matches):
    b = bad_listing(client, owner)
    delete(client, owner, b["id"])
    other = make_user(client, "other@khojlo.app", role="business_owner", name="Omar Other")
    again = complete_business(client, other, **extra)
    assert again["is_new"] is not matches


def test_a_listing_like_a_suspended_one_is_held(client, admin, owner, ali):
    b = complete_business(client, owner)
    client.post(f"{P}/admin/businesses/{b['id']}/suspend", headers=admin,
                json={"reason": "scam"})
    assert [(s.reason, s.name) for s in stones()] == [
        (TombstoneReason.suspended, "Brew & Bloom")]
    other = make_user(client, "other@khojlo.app", role="business_owner", name="Omar Other")
    again = complete_business(client, other, name="Fresh Start")
    assert "taken off Khojlo" in again["held_reason"]
    assert client.get(f"{P}/businesses/{again['id']}", headers=ali).status_code == 404
    flags = open_flags(client, admin)
    # The phone number also makes it a duplicate of the one that's still there, suspended.
    assert {f["rule"] for f in flags} >= {"removed_before"}
    assert next(f for f in flags if f["rule"] == "removed_before")["taken_down"]
    # An admin checks it and lets it through: it's New, and an edit doesn't hold it again.
    client.post(f"{P}/admin/businesses/{again['id']}/release", headers=admin, json={})
    assert page(client, again["id"])["is_new"]
    client.patch(f"{P}/businesses/{again['id']}", headers=other, json={"tagline": "Hello"})
    assert page(client, again["id"], ali)["held_reason"] == ""


def test_deleting_a_suspended_listing_does_not_clear_it(client, admin, owner):
    b = complete_business(client, owner)
    client.post(f"{P}/admin/businesses/{b['id']}/suspend", headers=admin,
                json={"reason": "scam"})
    delete(client, owner, b["id"])
    assert [s.reason for s in stones()] == [TombstoneReason.suspended]
    assert complete_business(client, owner)["held_reason"]


def test_reinstating_removes_the_record(client, admin, owner):
    b = complete_business(client, owner)
    url = f"{P}/admin/businesses/{b['id']}"
    client.post(f"{url}/suspend", headers=admin, json={"reason": "scam"})
    client.post(f"{url}/reinstate", headers=admin, json={})
    assert stones() == []
    assert page(client, b["id"])["is_new"]


def test_an_owners_other_branches_are_left_alone(client, admin, owner):
    """They were there first, and share the phone number."""
    first = bad_listing(client, owner)
    second = complete_business(client, owner, name="Brew & Bloom F-11", lat=33.69)
    delete(client, owner, first["id"])
    client.patch(f"{P}/businesses/{second['id']}", headers=owner, json={"tagline": "Hi"})
    seen = page(client, second["id"])
    assert seen["is_new_branch"] and not seen["is_new"] and open_flags(client, admin) == []


def test_fixing_a_mistake_straight_away_costs_nothing(client, owner):
    b = complete_business(client, owner)
    delete(client, owner, b["id"])
    assert stones() == [] and complete_business(client, owner)["is_new"]


def test_deleting_it_at_once_does_not_bring_new_back(client, admin, owner):
    b = complete_business(client, owner)
    client.post(f"{P}/admin/businesses/{b['id']}/new", headers=admin, json={"allowed": False})
    delete(client, owner, b["id"])
    assert not complete_business(client, owner)["is_new"]


def test_deleting_the_account_leaves_a_record_without_its_owner(client, owner):
    b = bad_listing(client, owner)
    r = client.request("DELETE", f"{P}/users/me", headers=owner,
                       json={"password": "password123"})
    assert r.status_code == 204, r.text
    [stone] = stones()
    assert (stone.business_id, stone.rating, stone.review_count) == (b["id"], 2.1, 14)
    assert stone.phone_hash and "1112233" not in stone.phone_hash
    assert (stone.latitude, stone.longitude) == (33.721, 73.053) or (
        round(stone.latitude, 3) == stone.latitude)
    assert stone.owner_id is None
    assert not {"phone", "address"} & set(Tombstone.__table__.columns.keys())


def test_records_expire_after_a_year(client, owner, monkeypatch):
    b = bad_listing(client, owner)
    delete(client, owner, b["id"])
    with TestingSessionLocal() as db:
        db.scalar(select(Tombstone)).expires_at = NOW - timedelta(days=1)
        db.commit()
    assert complete_business(client, owner)["is_new"]  # no longer counts, purged or not
    monkeypatch.setattr(activity_purge, "SessionLocal", TestingSessionLocal)
    activity_purge.main()
    assert stones() == []


def test_the_hash_depends_on_its_key(monkeypatch):
    first = tombstone_service.hash_phone("0300 1112233")
    assert first == tombstone_service.hash_phone("+92 300-1112233") != None  # noqa: E711
    assert tombstone_service.hash_phone("12345") is None
    monkeypatch.setattr(settings, "TRUST_HASH_KEY", "another key")
    assert tombstone_service.hash_phone("0300 1112233") != first


# ─────────────── reports ───────────────
def report(client, headers, business_id, reason) -> int:
    return client.post(f"{P}/businesses/{business_id}/report", headers=headers,
                       json={"reason": reason}).status_code


def test_not_actually_new_can_only_be_said_of_a_new_place(client, owner, ali):
    b = complete_business(client, owner)
    assert report(client, ali, b["id"], "not_new") == 201
    old = complete_business(client, owner, name="Purana", phone="0300 7778899",
                            opened_on=days_ago(900))
    assert report(client, ali, old["id"], "not_new") == 422
    assert report(client, ali, old["id"], "impersonation") == 201


def test_upholding_it_takes_new_away_and_nothing_else(client, admin, owner, ali, sent_emails):
    b = complete_business(client, owner)
    report(client, ali, b["id"], "not_new")
    url = f"{P}/admin/reports/business/{b['id']}"
    assert client.get(url, headers=admin).json()["uphold_label"] == "Take “New” away"
    r = client.post(f"{url}/resolve", headers=admin, json={"decision": "uphold",
                                                           "reason": "fake"})
    assert r.status_code == 200, r.text
    after = page(client, b["id"])
    assert not after["is_new"] and not after["is_suspended"]
    # Nor does it stand in the way of the badge.
    verify_email(client, owner, sent_emails)
    take_storefront(client, owner, b["id"])
    assert verification(client, owner, b["id"])["is_verified"]


def test_with_another_reason_it_still_suspends(client, admin, owner, ali):
    b = complete_business(client, owner)
    bob = make_user(client, "bob@khojlo.app", name="Bob Khan")
    report(client, ali, b["id"], "not_new")
    report(client, bob, b["id"], "scam")
    url = f"{P}/admin/reports/business/{b['id']}"
    assert client.get(url, headers=admin).json()["uphold_label"] == ""
    client.post(f"{url}/resolve", headers=admin, json={"decision": "uphold", "reason": "scam"})
    assert business_row(b["id"]).suspended_at is not None


def test_a_threat_over_a_review_can_be_reported(client, owner, ali):
    b = complete_business(client, owner)
    chat = client.post(f"{P}/conversations", headers=ali, json={"business_id": b["id"]}).json()
    r = client.post(f"{P}/conversations/{chat['id']}/report", headers=ali,
                    json={"reason": "review_threat"})
    assert r.status_code in (200, 201, 204), r.text


@pytest.mark.parametrize(("upheld", "dismissed", "record"), [
    (0, 0, 0.5), (8, 0, 0.9), (0, 8, 0.3), (2, 2, 0.5),
])
def test_a_reporters_record(upheld, dismissed, record):
    assert trust_service._record(upheld, dismissed) == pytest.approx(record)


def test_reports_weigh_by_who_makes_them(client, owner, ali, db):
    b = complete_business(client, owner)
    report(client, ali, b["id"], "scam")
    row = db.get(BusinessProfile, b["id"])
    ali_id = user_id(client, ali)

    def trust() -> float:
        db.expire_all()
        return trust_service.business_trust(db, [row])[b["id"]]

    def standing():
        return trust_service.standings(db, [ali_id])[ali_id]

    first = trust()
    assert standing().report_weight == pytest.approx(standing().trust * 0.5)
    # Three of Ali's other reports turn out wrong: this one counts for less.
    others = [complete_business(client, owner, name=f"Place {i}", phone=f"0300 222333{i}")
              for i in range(3)]
    for o in others:
        report(client, ali, o["id"], "scam")

    def decide(status):
        for r in db.scalars(select(BusinessReport).where(BusinessReport.business_id.in_(
                [o["id"] for o in others]))):
            r.status = status
        db.commit()

    decide("dismissed")
    assert standing().record < 0.5 and trust() >= first
    decide("actioned")
    assert standing().record > 0.5 and trust() <= first


def test_the_queue_puts_reliable_reports_first(client, admin, owner, ali):
    quiet = complete_business(client, owner)
    loud = complete_business(client, owner, name="Zilli", phone="0300 4445566")
    new = [make_user(client, f"n{i}@khojlo.app", name=f"New {i}") for i in range(2)]
    for headers in new:
        report(client, headers, loud["id"], "scam")
    report(client, ali, quiet["id"], "scam")
    ali_id = user_id(client, ali)
    with TestingSessionLocal() as db:
        ali_row = db.get(User, ali_id)
        ali_row.created_at, ali_row.is_verified = NOW - timedelta(days=200), True
        db.commit()
    items = client.get(f"{P}/admin/reports", headers=admin).json()["items"]
    assert [i["title"] for i in items] == ["Brew & Bloom", "Zilli"]


# ─────────────── claims Khojlo hasn't checked ───────────────
@pytest.mark.parametrize(("text", "claims"), [
    ("Halal certified and PFA approved kitchen", ["Halal certified", "Food authority approved"]),
    ("All phones PTA approved, 100% original", ["PTA approved", "100% original"]),
    ("Punjab Food Authority licensed", ["Food authority approved"]),
    ("ISO 9001 certified lab", ["ISO certified"]),
    ("Non-PTA approved phones, not halal certified", []),
    ("Halal food and original recipes", []),
    ("Government college road", []),
])
def test_what_counts_as_a_claim(text, claims):
    assert owner_claims.find(BusinessProfile(name="A", description=text)) == claims


def test_the_page_shows_claims_without_flagging_them(client, admin, owner):
    b = complete_business(client, owner, kai_notes="Halal certified. Cash only.")
    assert page(client, b["id"])["owner_claims"] == ["Halal certified"]
    assert open_flags(client, admin) == []
