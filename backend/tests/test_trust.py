"""Module 8 at 100% — trust and safety: holds and hides (BR-26), trust and reach (BR-25), the
weighted rating, review rings, page alerts and the admin's numbers."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.db import seed as seed_module
from app.jobs import rating_refresh
from app.models.business import BusinessProfile
from app.models.engagement import BusinessView
from app.models.moderation import ModerationAction, ModerationReason
from app.models.review import Review
from app.models.user import User, UserRole
from app.services import moderation_service as ms
from app.services import ring_service, trust_service
from app.services.review_service import refresh_rating, weighted_rating
from tests.conftest import TestingSessionLocal
from tests.moderation_support import (
    P,
    business_row,
    complete_business,
    inbox_titles,
    make_admin,
    make_user,
)

NOW = datetime.now(timezone.utc)
HATE = "Yeh qadiani hai, boycott karo"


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


@pytest.fixture
def business(client, owner):
    return complete_business(client, owner)


def flags(client, admin, status="open") -> list[dict]:
    return client.get(f"{P}/admin/flags", headers=admin, params={"status": status}).json()["items"]


def decide(client, admin, flag_id, decision):
    r = client.post(f"{P}/admin/flags/{flag_id}/resolve", headers=admin,
                    json={"decision": decision, "reason": "harassment"})
    assert r.status_code == 200, r.text
    return r.json()


def review(client, headers, business_id, comment, rating=1) -> dict:
    r = client.post(f"{P}/businesses/{business_id}/reviews", headers=headers,
                    json={"pledge": True, "rating": rating, "comment": comment})
    assert r.status_code == 201, r.text
    return r.json()


def public_reviews(client, business_id, headers=None) -> dict:
    return client.get(f"{P}/businesses/{business_id}/reviews", headers=headers or {}).json()


# ─────────────── hide at once (BR-26) ───────────────
def test_a_hateful_review_is_hidden_at_once_and_comes_back_if_dismissed(
        client, admin, owner, ali, business):
    r = review(client, ali, business["id"], HATE)
    assert r["under_review"] and not r["is_visible"]
    assert public_reviews(client, business["id"])["items"] == []
    assert public_reviews(client, business["id"], ali)["mine"]["under_review"]
    assert business_row(business["id"]).review_count == 0
    assert not any("review" in t.lower() for t in inbox_titles(client, owner))  # owner's spared
    assert len(inbox_titles(client, ali)) == 1

    [flag] = flags(client, admin)
    assert flag["label"] == "hate" and flag["taken_down"]
    decide(client, admin, flag["id"], "dismiss")
    assert len(public_reviews(client, business["id"])["items"]) == 1
    assert business_row(business["id"]).review_count == 1
    assert public_reviews(client, business["id"], ali)["mine"]["under_review"] is False
    # Editing something else doesn't hide it again: an admin already looked.
    client.patch(f"{P}/reviews/{r['id']}", headers=ali, json={"rating": 2})
    assert len(public_reviews(client, business["id"])["items"]) == 1


def test_upholding_a_hidden_review_removes_it_for_good(client, admin, ali, business):
    r = review(client, ali, business["id"], HATE)
    [flag] = flags(client, admin)
    decide(client, admin, flag["id"], "uphold")
    mine = public_reviews(client, business["id"], ali)["mine"]
    assert mine is None or (mine["is_visible"] is False and mine["under_review"] is False)
    client.patch(f"{P}/reviews/{r['id']}", headers=ali, json={"comment": "Nice now"})
    assert public_reviews(client, business["id"])["items"] == []  # editing can't undo it


def test_editing_the_hate_out_puts_the_review_back(client, ali, business):
    r = review(client, ali, business["id"], HATE)
    edited = client.patch(f"{P}/reviews/{r['id']}", headers=ali,
                          json={"comment": "Slow service"}).json()
    assert edited["is_visible"] and not edited["under_review"]
    assert len(public_reviews(client, business["id"])["items"]) == 1


def test_ordinary_abuse_is_flagged_but_stays_up(client, admin, ali, business):
    review(client, ali, business["id"], "Total bastards, never again")
    assert len(public_reviews(client, business["id"])["items"]) == 1
    [flag] = flags(client, admin)
    assert flag["taken_down"] is False


def test_owner_replies_are_checked(client, admin, owner, ali, business):
    r = review(client, ali, business["id"], "Cold food")
    reply = f"{P}/reviews/{r['id']}/reply"
    out = client.put(reply, headers=owner, json={"text": "Her number is 0301 2345678, call her"})
    assert out.status_code == 200 and out.json()["owner_reply"]["under_review"]
    assert public_reviews(client, business["id"])["items"][0]["owner_reply"] is None
    assert public_reviews(client, business["id"], ali)["mine"]["owner_reply"] is None
    assert not any("replied" in t for t in inbox_titles(client, ali))

    [flag] = flags(client, admin)
    assert (flag["target_type"], flag["label"]) == ("reply", "doxxing")
    decide(client, admin, flag["id"], "uphold")
    assert public_reviews(client, business["id"], owner)["items"][0]["owner_reply"] is None
    # They can answer properly.
    client.put(reply, headers=owner, json={"text": "Sorry about that, we'll do better."})
    assert public_reviews(client, business["id"])["items"][0]["owner_reply"]["text"]


# ─────────────── hold a look-alike (BR-26) ───────────────
def test_a_brand_look_alike_waits_for_an_admin(client, admin, owner, ali, pushes):
    held = complete_business(client, owner, name="Kababjees Express")
    assert held["is_held"] and "well-known brand" in held["held_reason"]
    bid = held["id"]
    assert client.get(f"{P}/businesses/{bid}", headers=ali).status_code == 404
    assert client.get(f"{P}/businesses/{bid}", headers=owner).status_code == 200
    names = [b["name"] for b in client.get(f"{P}/search",
                                           params={"q": "kababjees"}).json()["items"]]
    assert names == []
    assert pushes.sent == []
    # The owner can't publish it themselves, or get it verified.
    client.patch(f"{P}/businesses/{bid}", headers=owner, json={"is_published": True})
    assert business_row(bid).is_published is False
    r = client.post(f"{P}/admin/businesses/{bid}/verification", headers=admin,
                    json={"decision": "approve"})
    assert r.status_code >= 400

    waiting = client.get(f"{P}/admin/businesses", headers=admin, params={"status": "held"}).json()
    assert [b["id"] for b in waiting["items"]] == [bid] and waiting["items"][0]["is_held"]
    assert client.get(f"{P}/admin/overview", headers=admin).json()["held_businesses"] == 1
    v = client.get(f"{P}/businesses/{bid}/verification", headers=owner).json()
    assert v["is_held"] and v["held_reason"]

    r = client.post(f"{P}/admin/businesses/{bid}/release", headers=admin,
                    json={"note": "Called head office"})
    assert r.status_code == 200 and r.json()["is_held"] is False
    assert client.get(f"{P}/businesses/{bid}", headers=ali).status_code == 200
    # Later edits don't hold it again.
    client.patch(f"{P}/businesses/{bid}", headers=owner, json={"tagline": "Now open"})
    assert business_row(bid).held_at is None
    assert client.post(f"{P}/admin/businesses/{bid}/release", headers=admin,
                       json={}).status_code == 409


def test_renaming_a_held_listing_releases_it(client, owner, ali):
    bid = complete_business(client, owner, name="Kababjees Express")["id"]
    client.patch(f"{P}/businesses/{bid}", headers=owner, json={"name": "Kabab Corner F-7"})
    assert client.get(f"{P}/businesses/{bid}", headers=ali).status_code == 200


def test_upholding_the_brand_flag_suspends_it(client, admin, owner):
    bid = complete_business(client, owner, name="Kababjees Express")["id"]
    [flag] = flags(client, admin)
    assert flag["label"] == "impersonation" and flag["taken_down"]
    decide(client, admin, flag["id"], "uphold")
    b = business_row(bid)
    assert b.suspended_at is not None and b.held_at is None


def test_only_the_owner_is_told_why(client, owner, ali, business):
    assert client.get(f"{P}/businesses/{business['id']}", headers=ali).json()["held_reason"] == ""


# ─────────────── trust (BR-25) ───────────────
def make_person(db, email, *, days=0, verified=False, role=UserRole.customer) -> User:
    u = User(email=email, full_name=email.split("@")[0].title(), role=role,
             is_verified=verified, created_at=NOW - timedelta(days=days))
    db.add(u)
    db.flush()
    return u


def make_place(db, owner, name, **extra) -> BusinessProfile:
    b = BusinessProfile(owner_id=owner.id, name=name, **extra)
    db.add(b)
    db.flush()
    return b


def add_review(db, user, place, rating=5, *, days=0, **extra) -> Review:
    r = Review(user_id=user.id, business_id=place.id, rating=rating, comment="",
               created_at=NOW - timedelta(days=days), **extra)
    db.add(r)
    db.flush()
    return r


def test_account_trust_grows_with_time_and_drops_with_removed_reviews(db):
    new = make_person(db, "new@x.pk")
    old = make_person(db, "old@x.pk", days=200, verified=True)
    cheat = make_person(db, "cheat@x.pk", days=200, verified=True)
    boss = make_person(db, "boss@x.pk", days=200, role=UserRole.business_owner)
    places = [make_place(db, boss, f"P{i}") for i in range(3)]
    for p in places:
        add_review(db, old, p, days=60)
    add_review(db, cheat, places[0], days=60, is_approved=False)
    banned = make_person(db, "banned@x.pk", days=200)
    banned.is_banned = True
    db.flush()
    trust = trust_service.account_trust(db, [u.id for u in (new, old, cheat, banned)], NOW)
    assert trust[new.id] == 0.2
    assert trust[old.id] == 1.0
    assert trust[cheat.id] == pytest.approx(0.4)
    assert trust[banned.id] == 0


def test_the_rating_formula_worked_example():
    assert weighted_rating([], 4.0) == 4.0
    # Ten established 4★ reviews: exactly 4, and five brand-new 1★ accounts can't sink it.
    solid = [(4, 1.0)] * 10
    assert weighted_rating(solid, 3.5) == 4.0
    assert weighted_rating([*solid, *[(1, 0.2)] * 5], 3.5) == pytest.approx(41 / 11)


def test_old_accounts_outweigh_new_ones(db):
    boss = make_person(db, "boss@x.pk", days=200, role=UserRole.business_owner)
    a, b = make_place(db, boss, "A"), make_place(db, boss, "B")
    for i in range(4):
        add_review(db, make_person(db, f"old{i}@x.pk", days=200, verified=True), a, 5)
        add_review(db, make_person(db, f"new{i}@x.pk"), b, 5)
    refresh_rating(db, a, now=NOW)
    refresh_rating(db, b, now=NOW)
    assert a.rating > b.rating


def test_the_rating_job_updates_ratings(db):
    boss = make_person(db, "boss@x.pk", days=200, role=UserRole.business_owner)
    b = make_place(db, boss, "A", rating=5.0, review_count=1)
    add_review(db, make_person(db, "new@x.pk"), b, 5)
    db.commit()
    assert rating_refresh.run(db) == 1
    assert b.rating == 3.53
    assert rating_refresh.run(db) == 0


def test_reach_needs_the_badge_and_trust(db):
    boss = make_person(db, "boss@x.pk", days=200, verified=True, role=UserRole.business_owner)
    fresh = make_place(db, boss, "Unverified")
    good = make_place(db, boss, "Good", is_verified=True)
    bad = make_place(db, boss, "Held", is_verified=True, held_at=NOW)
    assert [trust_service.has_reach(db, b, NOW) for b in (fresh, good, bad)] == [
        False, True, False]


def test_offers_from_untrusted_businesses_are_not_pushed(client, admin, owner, ali, business,
                                                         pushes):
    """Verified, but with an upheld report and an open flag: the offer goes up, quietly."""
    bid = business["id"]
    client.post(f"{P}/admin/businesses/{bid}/verification", headers=admin,
                json={"decision": "approve"})
    client.post(f"{P}/businesses/{bid}/save", headers=ali, json={})
    add = {"title": "95% off everything", "deal_type": "percent_off", "deal_value": 95,
           "start_date": NOW.date().isoformat(), "is_active": True}
    db = TestingSessionLocal()
    from app.models.moderation import BusinessReport, BusinessReportReason, BusinessReportStatus
    db.add(BusinessReport(business_id=bid, reason=BusinessReportReason.scam,
                          status=BusinessReportStatus.actioned,
                          reporter_id=db.scalar(select(User.id).where(
                              User.email == "ali@khojlo.app"))))
    db.commit()
    db.close()
    r = client.post(f"{P}/businesses/{bid}/offers", headers=owner, json=add)
    assert r.status_code == 201, r.text
    assert not any("offer" in t.lower() for t in inbox_titles(client, ali))


# ─────────────── rings (R1 feature 16) ───────────────
def make_ring(db, accounts=4, places=3, *, rating=5, hours=2):
    boss = make_person(db, "boss@x.pk", days=200, role=UserRole.business_owner)
    spots = [make_place(db, boss, f"Spot {i}") for i in range(places)]
    people = [make_person(db, f"ring{i}@x.pk") for i in range(accounts)]
    for i, u in enumerate(people):
        for j, s in enumerate(spots):
            add_review(db, u, s, rating, days=(i * hours + j) / 24)
    db.commit()
    return people, spots


def test_a_ring_is_found_whole(db):
    people, spots = make_ring(db)
    [ring] = ring_service.rings(db, NOW)
    assert ring.praise and ring.accounts == tuple(u.id for u in people)
    assert ring.businesses == tuple(s.id for s in spots) and len(ring.reviews) == 12


@pytest.mark.parametrize("kwargs", [{"accounts": 2}, {"places": 2}, {"rating": 3},
                                    {"hours": 24 * 20}])
def test_not_a_ring(db, kwargs):
    """Too few people, too few places, lukewarm, or weeks apart."""
    make_ring(db, **kwargs)
    assert ring_service.rings(db, NOW) == []


def test_regulars_with_many_other_reviews_are_not_a_ring(db):
    people, _ = make_ring(db)
    boss = db.scalar(select(User).where(User.email == "boss@x.pk"))
    for i in range(4):
        other = make_place(db, boss, f"Other {i}")
        for u in people:
            if (u.id + i) % 4:  # each goes their own way
                add_review(db, u, other, 4, days=10 * i)
    for u in people:
        for k in range(2):
            add_review(db, u, make_place(db, boss, f"Only {u.id} {k}"), 5)
    assert all(len(r.accounts) < 4 for r in ring_service.rings(db, NOW))


def test_removing_a_ring_in_one_go(client, admin, db):
    people, spots = make_ring(db)
    for s in spots:
        refresh_rating(db, s)
    db.commit()
    [ring] = client.get(f"{P}/admin/rings", headers=admin).json()["items"]
    assert len(ring["accounts"]) == 4 and len(ring["businesses"]) == 3
    assert len(ring["reviews"]) == 12

    r = client.post(f"{P}/admin/rings/{ring['id']}/remove", headers=admin, json={"note": "Bought"})
    assert r.status_code == 200 and r.json()["items"] == []
    for s in spots:
        page = client.get(f"{P}/businesses/{s.id}").json()
        assert page["reviews_removed"] is True and page["review_count"] == 0
        assert page["rating"] == 0
        assert page["id"] and not page.get("suspension_reason")  # owners aren't punished
    db.expire_all()
    assert trust_service.account_trust(db, [people[0].id])[people[0].id] < 0.1
    assert client.post(f"{P}/admin/rings/{ring['id']}/remove", headers=admin,
                       json={}).status_code == 409
    log = client.get(f"{P}/admin/actions", headers=admin).json()["items"]
    assert any(a["label"] == "Removed a group of fake reviews" for a in log)


def test_dismissing_a_ring_keeps_it_off_the_list(client, admin, db):
    make_ring(db)
    [ring] = client.get(f"{P}/admin/rings", headers=admin).json()["items"]
    r = client.post(f"{P}/admin/rings/{ring['id']}/dismiss", headers=admin)
    assert r.json()["items"] == []
    assert db.scalar(select(Review).where(Review.is_approved.is_(False))) is None


# ─────────────── the page alert ───────────────
def test_the_alert_shows_for_30_days_and_only_for_fake_reviews(client, admin, ali, business, db):
    r = review(client, ali, business["id"], "Nice", rating=5)
    b = db.get(BusinessProfile, business["id"])
    row, boss = db.get(Review, r["id"]), db.scalar(
        select(User).where(User.role == UserRole.admin))
    ms.hide_review(db, boss, row, ModerationReason.spam)
    assert not trust_service.alert_is_on(b)
    row.is_approved = True
    ms.hide_review(db, boss, row, ModerationReason.fake)
    assert trust_service.alert_is_on(b)
    assert not trust_service.alert_is_on(b, NOW + timedelta(days=31))


# ─────────────── the admin's numbers ───────────────
def test_trust_numbers(client, admin, ali, business, db):
    r = review(client, ali, business["id"], HATE)
    [flag] = flags(client, admin)
    b = business["id"]
    other = complete_business(client, make_user(client, "o2@khojlo.app", role="business_owner"),
                              name="Other", phone="0300 5556677")["id"]
    up = NOW - timedelta(days=2)
    db.get(Review, r["id"]).created_at = up
    for a in db.scalars(select(ModerationAction)):  # hidden a day after it went up
        a.created_at = NOW - timedelta(days=1)
    db.add_all([BusinessView(business_id=b, created_at=NOW - timedelta(hours=h))
                for h in (1, 30, 40, 100)])  # two of them while it was up
    db.add_all([BusinessView(business_id=other, created_at=NOW - timedelta(hours=30))] )
    db.commit()
    decide(client, admin, flag["id"], "uphold")

    m = client.get(f"{P}/admin/trust-metrics", headers=admin).json()
    assert m["views"] == 5 and m["removed"] == 1
    assert m["prevalence"] == 0.4 and m["seen_before_removal"] == 2
    assert m["found_first"] == 1.0  # the rules, not a report
    assert m["new_listings"] == 2 and m["honest_held"] == 0
    assert m["rule_test"] is None or m["rule_test"]["fresh_cases"] == 14


def test_trust_numbers_with_nothing_to_measure(client, admin):
    m = client.get(f"{P}/admin/trust-metrics", headers=admin).json()
    assert m["prevalence"] is None and m["found_first"] is None and m["removed"] == 0


# ─────────────── the seed ───────────────
def test_the_seed_shows_every_r1_feature(client, db):
    seed_module.seed(db)
    [ring] = ring_service.rings(db)
    emails = set(db.scalars(select(User.email).where(User.id.in_(ring.accounts))))
    assert emails == set(seed_module.RING_EMAILS)
    held = db.scalars(select(BusinessProfile).where(BusinessProfile.held_at.is_not(None))).all()
    assert len(held) == 1 and not held[0].is_published
    assert db.scalar(select(Review).where(Review.held_at.is_not(None))) is not None
