"""Module 8 R2, stage 1: check-ins, Visited reviews, what visitors confirm, and the review
limits (SRS FR-35, BR-28, SEC-12)."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.throwaway_emails import is_throwaway
from app.models.business import BusinessProfile
from app.models.check_in import CheckIn
from app.models.moderation import FlagStatus, ModerationFlag
from app.models.review import Review
from app.models.user import User
from app.services import check_in_service as visits
from app.services.recs.profile import load_signals
from tests.conftest import TestingSessionLocal, auth, login, register

P = "/api/v1"
PIN = (33.7215, 73.0527)
# About 100 m and 300 m north of the pin.
NEAR = (33.7224, 73.0527)
FAR = (33.7242, 73.0527)


def person(client, name, **extra):
    """A customer: (headers, id). Old and verified enough to count as a trusted visitor."""
    register(client, f"{name}@khojlo.app", full_name=name.title(), **extra)
    with TestingSessionLocal() as db:
        user = db.scalar(select(User).where(User.email == f"{name}@khojlo.app"))
        user.created_at = datetime.now(timezone.utc) - timedelta(days=60)
        user.is_verified = True
        db.commit()
        user_id = user.id
    return auth(login(client, f"{name}@khojlo.app")), user_id


@pytest.fixture
def owner(client):
    return person(client, "owner", role="business_owner")[0]


@pytest.fixture
def shop(client, owner):
    return add_shop(client, owner)


@pytest.fixture
def ali(client):
    return person(client, "ali")[0]


def add_shop(client, owner, name="Brew & Bloom", pin=PIN):
    r = client.post(f"{P}/businesses", headers=owner, json={
        "name": name, "latitude": pin[0], "longitude": pin[1], "price_min": 300,
        "hours": [{"day_of_week": 0}]})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def check_in(client, headers, shop, at=NEAR, accuracy=20, **extra):
    return client.post(f"{P}/businesses/{shop}/check-in", headers=headers, json={
        "latitude": at[0], "longitude": at[1], "accuracy": accuracy, **extra})


def review(client, headers, shop, rating=5, pledge=True):
    return client.post(f"{P}/businesses/{shop}/reviews", headers=headers,
                       json={"rating": rating, "pledge": pledge})


def move_visits_back(**ago):
    with TestingSessionLocal() as db:
        for row in db.scalars(select(CheckIn)):
            row.created_at -= timedelta(**ago)
            row.day -= timedelta(days=timedelta(**ago).days)
        db.commit()


# ─────────────── "I'm here" ───────────────
def test_checking_in_at_the_shop(client, shop, ali):
    r = check_in(client, ali, shop)
    assert r.status_code == 201, r.text
    assert r.json()["business_id"] == shop and r.json()["answered"] is False
    mine = client.get(f"{P}/businesses/{shop}", headers=ali).json()["my_check_in"]
    assert mine["id"] == r.json()["id"]
    assert client.get(f"{P}/businesses/{shop}").json()["my_check_in"] is None  # signed out


def test_no_coordinates_are_kept(client, shop, ali):
    """SEC-12: there's nowhere to put them, and a refusal doesn't repeat them."""
    check_in(client, ali, shop)
    assert not {c.name for c in CheckIn.__table__.columns} & {
        "latitude", "longitude", "accuracy", "distance", "distance_km"}
    refused = check_in(client, person(client, "far")[0], shop, at=FAR)
    assert "33." not in refused.text and "73." not in refused.text


@pytest.mark.parametrize(("body", "words"), [
    ({"at": FAR}, "seem to be at"),
    ({"at": (-33.7215, -73.0527)}, "seem to be at"),
    ({"accuracy": 101}, "sure where you are"),
    ({"accuracy": 0}, "sure where you are"),  # how a phone says it doesn't know
    ({"is_mocked": True}, "made-up location"),
], ids=["too-far", "other-side", "too-vague", "unknown-accuracy", "mocked"])
def test_refused_with_a_reason(client, shop, ali, body, words):
    r = check_in(client, ali, shop, **body)
    assert r.status_code == 409 and words in r.json()["detail"]
    with TestingSessionLocal() as db:
        assert db.scalar(select(CheckIn)) is None


@pytest.mark.parametrize("body", [{"at": (91, 0)}, {"at": (0, 181)}, {"accuracy": -1}])
def test_impossible_positions_are_invalid(client, shop, ali, body):
    assert check_in(client, ali, shop, **body).status_code == 422


def test_who_and_where(client, owner, shop, ali):
    assert check_in(client, {}, shop).status_code == 401
    assert check_in(client, ali, 9999).status_code == 404
    own = check_in(client, owner, shop)
    assert own.status_code == 403 and "your own business" in own.json()["detail"]
    with TestingSessionLocal() as db:
        db.get(BusinessProfile, shop).latitude = db.get(BusinessProfile, shop).longitude = None
        db.commit()
    assert "on the map" in check_in(client, ali, shop).json()["detail"]
    client.patch(f"{P}/businesses/{shop}", headers=owner, json={"is_published": False})
    assert check_in(client, ali, shop).status_code == 404


def test_a_second_tap_the_same_day_is_the_same_visit(client, shop, ali):
    first, second = check_in(client, ali, shop), check_in(client, ali, shop)
    assert first.json()["id"] == second.json()["id"]
    move_visits_back(days=1)
    assert check_in(client, ali, shop).json()["id"] != first.json()["id"]


def test_ten_a_day(client, owner, ali, monkeypatch):
    monkeypatch.setattr(visits, "DAILY_LIMIT", 2)
    shops = [add_shop(client, owner, f"Shop {n}") for n in "ABC"]
    assert [check_in(client, ali, s).status_code for s in shops] == [201, 201, 429]


def test_nobody_is_in_two_cities_at_once(client, owner, shop, ali):
    karachi = (24.8607, 67.0011)
    other = add_shop(client, owner, "Harbour Books", karachi)
    assert check_in(client, ali, shop).status_code == 201
    r = check_in(client, ali, other, at=karachi)
    assert r.status_code == 409 and "far from here" in r.json()["detail"]
    move_visits_back(hours=20)
    assert check_in(client, ali, other, at=karachi).status_code == 201


def test_a_check_in_goes_with_the_account(client, shop, ali):
    check_in(client, ali, shop)
    r = client.request("DELETE", f"{P}/users/me", headers=ali, json={"password": "password123"})
    assert r.status_code == 204
    with TestingSessionLocal() as db:
        assert db.scalar(select(CheckIn)) is None


def test_visits_are_forgotten_after_90_days(client, shop, ali):
    check_in(client, ali, shop)
    review(client, ali, shop)
    with TestingSessionLocal() as db:
        now = datetime.now(timezone.utc)
        assert visits.purge_old(db, now + timedelta(days=89)) == 0
        assert visits.purge_old(db, now + timedelta(days=91)) == 1
        assert db.scalar(select(Review)).visited is True  # the review keeps its badge


# ─────────────── Visited reviews ───────────────
def test_a_review_after_a_visit_is_visited(client, shop, ali):
    check_in(client, ali, shop)
    assert review(client, ali, shop).json()["visited"] is True
    bob = person(client, "bob")[0]
    assert review(client, bob, shop).json()["visited"] is False
    page = client.get(f"{P}/businesses/{shop}/reviews").json()
    assert (page["summary"]["count"], page["summary"]["visited"]) == (2, 1)
    assert sorted(r["visited"] for r in page["items"]) == [False, True]


@pytest.mark.parametrize(("days", "visited"), [(29, True), (31, False)])
def test_the_visit_counts_for_thirty_days(client, shop, ali, days, visited):
    check_in(client, ali, shop)
    move_visits_back(days=days)
    assert review(client, ali, shop).json()["visited"] is visited


def test_a_visit_elsewhere_doesnt_count(client, owner, shop, ali):
    check_in(client, ali, add_shop(client, owner, "Next door"))
    assert review(client, ali, shop).json()["visited"] is False


def test_visiting_then_editing_the_review(client, shop, ali):
    r = review(client, ali, shop).json()
    check_in(client, ali, shop)
    url = f"{P}/reviews/{r['id']}"
    assert client.patch(url, headers=ali, json={"rating": 4}).json()["visited"] is True
    move_visits_back(days=40)  # a later edit doesn't take it away
    assert client.patch(url, headers=ali, json={"rating": 3}).json()["visited"] is True


def test_a_visited_review_weighs_half_as_much_again(client, shop):
    def rating_after(visited):
        with TestingSessionLocal() as db:
            for row in db.scalars(select(Review)):
                row.visited = visited
            from app.services.review_service import refresh_rating
            b = db.get(BusinessProfile, shop)
            refresh_rating(db, b)
            db.commit()
            return b.rating

    headers, user_id = person(client, "amna")
    review(client, headers, shop, rating=5)
    with TestingSessionLocal() as db:
        from app.services.trust_service import account_trust
        t = account_trust(db, [user_id])[user_id]
    # One review and the 3.5 that fills the gap up to 10.
    assert rating_after(False) == pytest.approx((5 * t + (10 - t) * 3.5) / 10, abs=0.005)
    t *= 1.5
    assert rating_after(True) == pytest.approx((5 * t + (10 - t) * 3.5) / 10, abs=0.005)


# ─────────────── what visitors confirm ───────────────
def visit_and_say(client, name, shop, *wrong, trusted=True):
    headers, user_id = person(client, name)
    if not trusted:
        with TestingSessionLocal() as db:
            db.get(User, user_id).created_at = datetime.now(timezone.utc)
            db.commit()
    visit = check_in(client, headers, shop).json()["id"]
    r = client.put(f"{P}/check-ins/{visit}/answers", headers=headers,
                   json={"wrong": list(wrong)})
    assert r.status_code == 200 and r.json()["answered"] is True, r.text
    return headers, visit


def page(client, shop):
    return client.get(f"{P}/businesses/{shop}").json()


def test_two_visitors_confirm_the_page(client, shop):
    visit_and_say(client, "one", shop)
    assert page(client, shop)["confirmed_by_visitors"] == []
    visit_and_say(client, "two", shop, "prices")
    out = page(client, shop)
    assert out["confirmed_by_visitors"] == ["hours", "location"]
    assert out["last_confirmed_open"] is not None
    visit_and_say(client, "three", shop)
    assert page(client, shop)["confirmed_by_visitors"] == ["hours", "prices", "location"]


def test_new_accounts_confirm_nothing(client, shop):
    visit_and_say(client, "one", shop)
    visit_and_say(client, "two", shop, trusted=False)
    out = page(client, shop)
    assert out["confirmed_by_visitors"] == [] and out["last_confirmed_open"] is None


def test_one_person_cant_confirm_twice(client, shop):
    headers, _ = visit_and_say(client, "one", shop)
    move_visits_back(days=1)
    again = check_in(client, headers, shop).json()["id"]
    client.put(f"{P}/check-ins/{again}/answers", headers=headers, json={"wrong": []})
    assert page(client, shop)["confirmed_by_visitors"] == []


def test_details_the_page_doesnt_show_arent_confirmed(client, owner):
    r = client.post(f"{P}/businesses", headers=owner, json={
        "name": "Bare", "latitude": PIN[0], "longitude": PIN[1]})
    for name in ("one", "two"):
        visit_and_say(client, name, r.json()["id"])
    assert page(client, r.json()["id"])["confirmed_by_visitors"] == ["location"]


def test_the_owner_changing_something_starts_it_again(client, owner, shop):
    for name in ("one", "two"):
        visit_and_say(client, name, shop)

    def edit(body):
        assert client.patch(f"{P}/businesses/{shop}", headers=owner, json=body).status_code == 200
        return page(client, shop)["confirmed_by_visitors"]

    assert edit({"tagline": "Coffee", "price_min": 300}) == ["hours", "prices", "location"]
    assert edit({"price_min": 900}) == ["hours", "location"]
    assert edit({"address": "Somewhere else"}) == ["hours"]
    url = f"{P}/businesses/{shop}/hours"
    same = [{"day_of_week": 0}]
    client.put(url, headers=owner, json={"hours": same})
    assert page(client, shop)["confirmed_by_visitors"] == ["hours"]
    client.put(url, headers=owner, json={"hours": [{"day_of_week": 0, "opens": "11:00"}]})
    assert page(client, shop)["confirmed_by_visitors"] == []


def test_answers_go_stale(client, shop):
    for name in ("one", "two"):
        visit_and_say(client, name, shop)
    move_visits_back(days=61)
    out = page(client, shop)
    assert out["confirmed_by_visitors"] == [] and out["last_confirmed_open"] is None


def test_closed_for_good_is_flagged_for_an_admin(client, shop):
    def flags():
        with TestingSessionLocal() as db:
            return [(f.rule, f.status) for f in db.scalars(select(ModerationFlag))]

    visit_and_say(client, "one", shop, "closed")
    assert flags() == []
    headers, visit = visit_and_say(client, "two", shop, "closed")
    assert flags() == [("visitors_closed", FlagStatus.open)]
    assert page(client, shop)["last_confirmed_open"] is None
    # It stays up: an admin decides.
    assert client.get(f"{P}/businesses/{shop}").status_code == 200
    # They tapped the wrong thing.
    client.put(f"{P}/check-ins/{visit}/answers", headers=headers, json={"wrong": []})
    assert flags() == [("visitors_closed", FlagStatus.cleared)]


def test_only_the_visitor_answers_and_not_for_ever(client, shop, ali):
    visit = check_in(client, ali, shop).json()["id"]
    url = f"{P}/check-ins/{visit}/answers"
    other = person(client, "other")[0]
    assert client.put(url, headers=other, json={"wrong": []}).status_code == 404
    assert client.put(url, json={"wrong": []}).status_code == 401
    assert client.put(url, headers=ali, json={"wrong": ["smell"]}).status_code == 422
    move_visits_back(days=8)
    assert client.put(url, headers=ali, json={"wrong": []}).status_code == 409


# ─────────────── the feed (Module 10) ───────────────
def test_a_visit_teaches_the_feed(client, shop, ali):
    check_in(client, ali, shop)
    with TestingSessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "ali@khojlo.app"))
        found = load_signals(db, user, datetime.now(timezone.utc), [])
    assert [(a.kind, a.business_id) for a in found.actions] == [("visit", shop)]


# ─────────────── review limits (BR-28) ───────────────
def test_a_new_account_waits_a_day(client, shop, monkeypatch):
    monkeypatch.setattr(settings, "REVIEW_MIN_ACCOUNT_HOURS", 24)
    register(client, "fresh@khojlo.app")
    fresh = auth(login(client, "fresh@khojlo.app"))
    r = review(client, fresh, shop)
    assert r.status_code == 403 and "about 24 hours" in r.json()["detail"]
    seen = client.get(f"{P}/businesses/{shop}/reviews", headers=fresh).json()
    assert seen["can_review"] is False and "after 24 hours" in seen["review_wait"]
    with TestingSessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "fresh@khojlo.app"))
        user.created_at = datetime.now(timezone.utc) - timedelta(hours=23, minutes=30)
        db.commit()
    assert "about 1 hour." in review(client, fresh, shop).json()["detail"]
    with TestingSessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "fresh@khojlo.app"))
        user.created_at -= timedelta(hours=1)
        db.commit()
    seen = client.get(f"{P}/businesses/{shop}/reviews", headers=fresh).json()
    assert seen["can_review"] is True and seen["review_wait"] is None
    assert review(client, fresh, shop).status_code == 201


def test_a_few_reviews_a_day(client, owner, ali, monkeypatch):
    monkeypatch.setattr(settings, "REVIEW_DAILY_LIMIT", 2)
    shops = [add_shop(client, owner, f"Shop {n}") for n in "ABCD"]
    first = review(client, ali, shops[0])
    assert first.status_code == review(client, ali, shops[1]).status_code == 201
    r = review(client, ali, shops[2])
    assert r.status_code == 403 and "2 reviews a day" in r.json()["detail"]
    # Editing is free; deleting doesn't make room.
    url = f"{P}/reviews/{first.json()['id']}"
    assert client.patch(url, headers=ali, json={"rating": 2}).status_code == 200
    assert client.delete(url, headers=ali).status_code == 204
    assert review(client, ali, shops[3]).status_code == 403


def test_the_pledge_must_be_ticked(client, shop, ali):
    r = review(client, ali, shop, pledge=False)
    assert r.status_code == 422 and "nobody paid you" in r.json()["detail"]
    r = client.post(f"{P}/businesses/{shop}/reviews", headers=ali, json={"rating": 5})
    assert r.status_code == 422  # never assumed
    assert review(client, ali, shop).status_code == 201
    with TestingSessionLocal() as db:
        assert db.scalar(select(Review)).pledged_at is not None


@pytest.mark.parametrize(("email", "refused"), [
    ("a@mailinator.com", True), ("a@MAILINATOR.COM", True), ("a@x.yopmail.com", True),
    ("a@gmail.com", False), ("a@notmailinator.com", False), ("a@khojlo.app", False),
])
def test_throwaway_addresses(email, refused):
    assert is_throwaway(email) is refused


def test_throwaway_addresses_cant_sign_up(client):
    r = register(client, "a@mailinator.com")
    assert r.status_code == 422 and "your own email" in r.json()["detail"]
    with TestingSessionLocal() as db:
        assert db.scalar(select(User)) is None
