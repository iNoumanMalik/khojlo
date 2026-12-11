"""Module 8 R2: ways people could cheat stages 1 and 2, found by trying them on 11 Dec 2026
(SRS FR-35, FR-37, BR-24, BR-26, BR-28). Each test is a cheat that used to work."""
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.inbox import inbox_key
from app.models.business import BusinessProfile
from app.models.check_in import CheckIn
from app.models.review import Review
from app.models.tombstone import Tombstone
from app.models.user import User
from app.services import reserved_names
from app.services import trust_service as ts
from tests.conftest import TestingSessionLocal, login, register
from tests.moderation_support import (
    P,
    business_row,
    category_id,
    complete_business,
    inbox_titles,
    make_admin,
    make_user,
    take_storefront,
    user_id,
    verify_email,
)

NOW = datetime.now(timezone.utc)
PIN = (33.7215, 73.0527)
KARACHI = (24.86, 67.01)


@pytest.fixture
def admin(client):
    return make_admin(client)


@pytest.fixture
def owner(client):
    return make_user(client, "owner@khojlo.app", role="business_owner", name="Sara Owner")


@pytest.fixture
def ali(client):
    return make_user(client, "ali@khojlo.app", name="Ali Raza")


def change(business_id, **fields):
    with TestingSessionLocal() as db:
        b = db.get(BusinessProfile, business_id)
        for name, value in fields.items():
            setattr(b, name, value)
        db.commit()


def edit(client, owner, business_id, **fields):
    r = client.patch(f"{P}/businesses/{business_id}", headers=owner, json=fields)
    assert r.status_code == 200, r.text
    return r.json()


def flags(client, admin) -> dict:
    items = client.get(f"{P}/admin/flags", headers=admin).json()["items"]
    return {f["rule"]: f for f in items}


def resolve(client, admin, flag, decision):
    r = client.post(f"{P}/admin/flags/{flag['id']}/resolve", headers=admin,
                    json={"decision": decision, "reason": "other"})
    assert r.status_code == 200, r.text


def suspend(client, admin, business_id):
    r = client.post(f"{P}/admin/businesses/{business_id}/suspend", headers=admin,
                    json={"reason": "scam"})
    assert r.status_code == 200, r.text


def reinstate(client, admin, business_id):
    r = client.post(f"{P}/admin/businesses/{business_id}/reinstate", headers=admin, json={})
    assert r.status_code == 200, r.text


def report(client, headers, business_id, reason="scam"):
    r = client.post(f"{P}/businesses/{business_id}/report", headers=headers,
                    json={"reason": reason})
    assert r.status_code in (200, 201), r.text


def old_and_bad(client, owner, **extra) -> dict:
    b = complete_business(client, owner, **extra)
    change(b["id"], rating=2.1, review_count=14, created_at=NOW - timedelta(days=60))
    return b


# ─────────────── 1. a second copy ───────────────
@pytest.mark.parametrize("extra", [
    {}, {"name": "Brew & Bloom Cafe", "phone": "0321 0001112"}, {"name": "Sunrise Coffee"},
    {"lat": None, "lng": None},
])
def test_a_second_copy_is_not_new(client, admin, owner, extra):
    old_and_bad(client, owner)
    copy = complete_business(client, owner, **extra)
    assert not copy["is_new"] and not copy["held_reason"]
    flag = flags(client, admin)["own_copy"]
    assert "“Brew & Bloom”" in flag["detail"] and flag["label"] == "duplicate"


def test_an_admin_settles_a_second_copy(client, admin, owner):
    old_and_bad(client, owner)
    a, b = complete_business(client, owner), complete_business(client, owner)
    first, second = (f for f in client.get(f"{P}/admin/flags", headers=admin).json()["items"]
                     if f["rule"] == "own_copy")
    resolve(client, admin, first, "dismiss")  # the newest comes first
    assert business_row(b["id"]).new_revoked_at is None
    assert edit(client, owner, b["id"], tagline="Hi")["is_new"]  # not asked again
    resolve(client, admin, second, "uphold")
    row = business_row(a["id"])
    assert row.new_revoked_at is not None and row.suspended_at is None


def test_a_branch_elsewhere_is_a_branch(client, admin, owner):
    old_and_bad(client, owner)
    b = complete_business(client, owner, name="Brew & Bloom F-11", lat=33.69)
    assert b["is_new_branch"] and not b["is_new"] and not flags(client, admin)


def test_a_different_business_next_door_is_new(client, admin, owner):
    old_and_bad(client, owner)
    b = complete_business(client, owner, name="Sara Books", phone="0321 0001112")
    assert b["is_new"] and not flags(client, admin)


def test_the_first_listing_is_not_the_copy(client, admin, owner):
    first = complete_business(client, owner)
    complete_business(client, owner)
    assert edit(client, owner, first["id"], tagline="Hi")["is_new"]


# ─────────────── 2 and 4. names and the category ───────────────
@pytest.mark.parametrize("text", ["Verified", "✔ Verified", "Khojlo Verified", "V3rified",
                                  "Official", "✅ Cafe", "New", "Top-rated", "تصدیق شدہ"])
def test_the_category_cannot_look_like_a_badge(client, owner, text):
    other = category_id("other", "Other")
    r = client.post(f"{P}/businesses", headers=owner,
                    json={"name": "Shop", "category_id": other, "custom_category": text})
    assert r.status_code == 422, text
    b = client.post(f"{P}/businesses", headers=owner, json={
        "name": "Shop", "category_id": other, "custom_category": "Calligraphy studio"}).json()
    r = client.patch(f"{P}/businesses/{b['id']}", headers=owner, json={"custom_category": text})
    assert r.status_code == 422


@pytest.mark.parametrize("name", [
    "Khójlo", "Khoojlo", "кhojlo", "Khoјlo", "ᴋʜᴏᴊʟᴏ", "🅺🅷🅾🅹🅻🅾", "KhaadiOfficial",
    "OfficialStore", "Vérified Shop", "Verifed Shop", "Brew & Bloom ✔️", "Brew ✅", "Brew 🛡️"])
def test_tricks_with_business_names(name):
    assert reserved_names.business_name_problem(name)
    assert reserved_names.person_name_problem(name)


@pytest.mark.parametrize("name", ["AdminTeam", "Supportteam", "Admins", "Moderator",
                                  "Customer Care", "Help Moderator", "Admin1"])
def test_tricks_with_peoples_names(name):
    assert reserved_names.person_name_problem(name)


@pytest.mark.parametrize("name", [
    "Saad Minhas", "Badminton Hub", "Café Déjà Vu", "Overfed Burgers", "Al-Support Orthotics",
    "Khoja Sweets", "کھوجی دکان", "Office Café", "Brew ☕ Bloom", "Veri Good Cakes"])
def test_ordinary_names_are_left_alone(name):
    assert reserved_names.business_name_problem(name) is None


@pytest.mark.parametrize("name", ["Saad Minhas", "Sadmin Ali", "José Núñez", "محمد علی"])
def test_ordinary_people_are_left_alone(name):
    assert reserved_names.person_name_problem(name) is None


# ─────────────── 3. deleting it before an admin decides ───────────────
@pytest.mark.parametrize("age", [0, 30])
def test_deleting_a_reported_listing_keeps_the_reports(client, admin, owner, ali, age):
    b = complete_business(client, owner)
    change(b["id"], created_at=NOW - timedelta(days=age))
    report(client, ali, b["id"])
    client.delete(f"{P}/businesses/{b['id']}", headers=owner)
    again = complete_business(client, owner)
    assert not again["is_new"] and not again["held_reason"]
    assert "1 report waiting (scam)" in flags(client, admin)["reported_before"]["detail"]


def test_deleting_a_flagged_listing_is_remembered(client, owner):
    b = complete_business(client, owner, description="Pay the advance to 0300 1234567 on "
                          "JazzCash to confirm your prize")
    client.delete(f"{P}/businesses/{b['id']}", headers=owner)
    assert not complete_business(client, owner)["is_new"]


# ─────────────── 5. after a suspension ───────────────
@pytest.mark.parametrize("extra", [{"name": "Brew & Bloom Cafe"},
                                   {"name": "Brew and Bloom Coffee House"},
                                   {"lat": None, "lng": None}])
def test_someone_else_adding_it_again_is_held(client, admin, owner, extra):
    b = complete_business(client, owner)
    suspend(client, admin, b["id"])
    friend = make_user(client, "friend@khojlo.app", role="business_owner", name="Friend")
    again = complete_business(client, friend, phone="0321 0001112", **extra)
    assert again["held_reason"] and not business_row(again["id"]).is_published


def test_anything_else_its_owner_adds_is_held(client, admin, owner):
    b = complete_business(client, owner)
    suspend(client, admin, b["id"])
    other = complete_business(client, owner, name="Sara Books", phone="0321 0001112", lat=33.6)
    assert other["held_reason"]
    flag = flags(client, admin)["removed_before"]
    assert flag["detail"].startswith("Its owner also had “Brew & Bloom”")
    resolve(client, admin, flag, "dismiss")
    assert edit(client, owner, other["id"], name="Sara Books F-8")["is_new"]  # not asked again
    assert business_row(other["id"]).held_at is None


def test_deleting_the_suspended_one_first_does_not_help(client, admin, owner):
    b = complete_business(client, owner)
    suspend(client, admin, b["id"])
    client.delete(f"{P}/businesses/{b['id']}", headers=owner)
    assert complete_business(client, owner, name="Sara Books", phone="0321 0001112",
                             lat=33.6)["held_reason"]


def test_reinstating_it_releases_the_others(client, admin, owner):
    b = complete_business(client, owner)
    suspend(client, admin, b["id"])
    other = complete_business(client, owner, name="Sara Books", phone="0321 0001112", lat=33.6)
    reinstate(client, admin, b["id"])
    row = business_row(other["id"])
    assert row.held_at is None and row.is_published and row.new_revoked_at is None
    assert not flags(client, admin)


def test_a_spare_copy_is_flagged_when_the_first_is_suspended(client, admin, owner):
    b = complete_business(client, owner)
    spare = complete_business(client, owner, name="Brew & Bloom F-11", lat=33.69)
    assert not flags(client, admin)
    suspend(client, admin, b["id"])
    assert "twin_listing" in flags(client, admin)
    assert business_row(spare["id"]).is_published  # it may be an honest branch
    reinstate(client, admin, b["id"])
    assert not flags(client, admin)


def test_a_spare_listing_renamed_to_it_is_flagged(client, admin, owner):
    b = complete_business(client, owner)
    spare = complete_business(client, owner, name="Sara Books", phone="0321 0001112", lat=33.6)
    suspend(client, admin, b["id"])
    assert not flags(client, admin)  # nothing like it
    edit(client, owner, spare["id"], name="Brew & Bloom")
    assert "twin_listing" in flags(client, admin)


def test_a_ban_still_takes_everything_down(client, admin, owner):
    ids = [complete_business(client, owner)["id"],
           complete_business(client, owner, name="Brew & Bloom F-11", lat=33.69)["id"]]
    r = client.post(f"{P}/admin/users/{user_id(client, owner)}/action", headers=admin,
                    json={"action": "ban", "reason": "scam"})
    assert r.status_code == 200, r.text
    assert all(business_row(i).suspended_at for i in ids)
    assert "twin_listing" not in flags(client, admin)


# ─────────────── 6. the opening date ───────────────
@pytest.mark.parametrize(("said", "then"), [
    ({"opened_on": "2019-03-05"}, {"opened_on": None}),
    ({"opened_on": "2019-03-05"}, {"opened_on": date.today().isoformat()}),
    ({"is_branch": True}, {"is_branch": False}),
])
def test_taking_back_the_opening_date(client, admin, owner, said, then):
    b = complete_business(client, owner, **said)
    assert not b["is_new"]
    assert not edit(client, owner, b["id"], **then)["is_new"]
    flag = flags(client, admin)["date_changed"]
    assert "2019" in flag["detail"] or "branch" in flag["detail"]
    assert "New on Khojlo" not in " ".join(inbox_titles(client, owner))
    resolve(client, admin, flag, "dismiss")
    assert client.get(f"{P}/businesses/{b['id']}").json()["is_new"]


def test_upholding_that_does_not_suspend_it(client, admin, owner):
    b = complete_business(client, owner, opened_on="2019-03-05")
    edit(client, owner, b["id"], opened_on=None)
    resolve(client, admin, flags(client, admin)["date_changed"], "uphold")
    row = business_row(b["id"])
    assert row.suspended_at is None and row.new_revoked_at is not None


def test_both_at_once_need_both_settled(client, admin, owner):
    """Dismissing one flag doesn't give back what another took."""
    old_and_bad(client, owner)
    b = complete_business(client, owner, opened_on="2019-03-05")
    edit(client, owner, b["id"], opened_on=None)
    found = flags(client, admin)
    resolve(client, admin, found["date_changed"], "dismiss")
    assert not client.get(f"{P}/businesses/{b['id']}").json()["is_new"]
    resolve(client, admin, found["own_copy"], "dismiss")
    assert client.get(f"{P}/businesses/{b['id']}").json()["is_new"]


# ─────────────── 7. moving the pin ───────────────
def visit(client, headers, b, at):
    r = client.post(f"{P}/businesses/{b['id']}/check-in", headers=headers,
                    json={"latitude": at[0], "longitude": at[1], "accuracy": 10})
    assert r.status_code == 201, r.text


def rate(client, headers, b):
    r = client.post(f"{P}/businesses/{b['id']}/reviews", headers=headers,
                    json={"rating": 5, "comment": "Great", "pledge": True})
    assert r.status_code == 201, r.text
    return r.json()


def move(client, owner, b, at):
    edit(client, owner, b["id"], latitude=at[0] if at else None, longitude=at[1] if at else None)


def visited(b) -> list[bool]:
    with TestingSessionLocal() as db:
        return list(db.scalars(select(Review.visited).where(Review.business_id == b["id"])))


@pytest.mark.parametrize("via_no_pin", [False, True])
def test_a_visit_to_a_moved_pin_does_not_count(client, owner, ali, via_no_pin):
    b = complete_business(client, owner)
    move(client, owner, b, KARACHI)
    visit(client, ali, b, KARACHI)
    assert rate(client, ali, b)["visited"]
    if via_no_pin:
        move(client, owner, b, None)
    move(client, owner, b, PIN)
    assert visited(b) == [False]
    with TestingSessionLocal() as db:
        assert list(db.scalars(select(CheckIn))) == []


def test_checking_in_first_and_reviewing_later_does_not_help(client, owner, ali):
    b = complete_business(client, owner)
    move(client, owner, b, KARACHI)
    visit(client, ali, b, KARACHI)
    move(client, owner, b, PIN)
    assert not rate(client, ali, b)["visited"]


def test_starting_at_the_wrong_place_does_not_help(client, owner, ali):
    b = complete_business(client, owner, lat=KARACHI[0], lng=KARACHI[1])
    visit(client, ali, b, KARACHI)
    rate(client, ali, b)
    move(client, owner, b, PIN)
    assert visited(b) == [False]


def test_small_steps_add_up(client, owner, ali):
    b = complete_business(client, owner)
    visit(client, ali, b, PIN)
    rate(client, ali, b)
    for step in range(1, 4):  # about 130 m each
        move(client, owner, b, (PIN[0] + 0.0012 * step, PIN[1]))
        assert visited(b) == [step < 3]


def test_the_rating_is_worked_out_again(client, owner, ali):
    b = complete_business(client, owner)
    visit(client, ali, b, PIN)
    rate(client, ali, b)
    other = make_user(client, "other@khojlo.app", name="Other")
    client.post(f"{P}/businesses/{b['id']}/reviews", headers=other,
                json={"rating": 1, "pledge": True})
    before = business_row(b["id"]).rating
    move(client, owner, b, KARACHI)
    assert business_row(b["id"]).rating < before


# ─────────────── 8. "Not actually new" reports ───────────────
def test_not_new_reports_do_not_cost_reach(client, owner, sent_emails):
    b = complete_business(client, owner)
    verify_email(client, owner, sent_emails)
    take_storefront(client, owner, b["id"])

    def trust() -> float:
        with TestingSessionLocal() as db:
            return ts.business_trust(db, [db.get(BusinessProfile, b["id"])])[b["id"]]

    before = trust()
    rivals = []
    for i in range(6):
        h = make_user(client, f"rival{i}@khojlo.app", name=f"Rival {i}")
        rivals.append(user_id(client, h))
        report(client, h, b["id"], "not_new")
    with TestingSessionLocal() as db:
        for user in db.scalars(select(User).where(User.id.in_(rivals))):
            user.created_at, user.is_verified = NOW - timedelta(days=200), True
        db.commit()
    assert trust() == before
    with TestingSessionLocal() as db:
        assert ts.has_reach(db, db.get(BusinessProfile, b["id"]))


# ─────────────── 9. easy fake accounts ───────────────
def test_a_review_needs_a_verified_email(client, owner, ali, sent_emails, monkeypatch):
    monkeypatch.setattr(settings, "REVIEW_NEEDS_VERIFIED_EMAIL", True)
    b = complete_business(client, owner)
    url = f"{P}/businesses/{b['id']}/reviews"
    page = client.get(url, headers=ali).json()
    assert not page["can_review"] and page["verify_email"] and "verify" in page["review_wait"]
    r = client.post(url, headers=ali, json={"rating": 5, "pledge": True})
    assert r.status_code == 403 and "verify your email" in r.json()["detail"]
    verify_email(client, ali, sent_emails)
    page = client.get(url, headers=ali).json()
    assert page["can_review"] and not page["verify_email"]
    rate(client, ali, b)


def test_a_google_account_is_verified_enough(client, owner, ali, monkeypatch):
    monkeypatch.setattr(settings, "REVIEW_NEEDS_VERIFIED_EMAIL", True)
    b = complete_business(client, owner)
    with TestingSessionLocal() as db:
        db.get(User, user_id(client, ali)).google_id = "g-1"
        db.commit()
    rate(client, ali, b)


def test_owners_and_visitors_are_not_asked(client, owner, monkeypatch):
    monkeypatch.setattr(settings, "REVIEW_NEEDS_VERIFIED_EMAIL", True)
    b = complete_business(client, owner)
    for headers in (owner, {}):
        page = client.get(f"{P}/businesses/{b['id']}/reviews", headers=headers).json()
        assert not page["verify_email"] and page["review_wait"] is None


@pytest.mark.parametrize(("email", "key"), [
    ("Ali.Raza+2@Gmail.com", "aliraza@gmail.com"),
    ("aliraza@googlemail.com", "aliraza@gmail.com"),
    ("ali.raza+x@outlook.com", "ali.raza@outlook.com"),
    ("ali.raza@nust.edu.pk", "ali.raza@nust.edu.pk"),
    ("+@example.com", "+@example.com"),
])
def test_which_mailbox_an_address_reaches(email, key):
    assert inbox_key(email) == key


@pytest.mark.parametrize("email", ["fake+2@gmail.com", "f.a.k.e@gmail.com", "FAKE@gmail.com",
                                   "fake@googlemail.com"])
def test_one_account_for_each_mailbox(client, email):
    make_user(client, "fake@gmail.com", name="One")
    r = register(client, email)
    assert r.status_code == 409
    # The same letters in capitals are the same email, not another spelling of it.
    expected = "already registered" if email.lower() == "fake@gmail.com" else "Sign in"
    assert expected in r.json()["detail"]
    assert register(client, "fake2@gmail.com").status_code == 201


def test_a_teammate_can_switch_that_off(client, monkeypatch):
    monkeypatch.setattr(settings, "ONE_ACCOUNT_PER_MAILBOX", False)
    make_user(client, "me@gmail.com")
    assert register(client, "me+owner@gmail.com").status_code == 201


@pytest.fixture
def google(client, monkeypatch):
    def sign_in(email, sub="g-1"):
        monkeypatch.setattr("app.api.auth.verify_google_id_token",
                            lambda token: {"sub": sub, "email": email, "name": "Ali Raza"})
        r = client.post(f"{P}/auth/google", json={"id_token": "t"})
        assert r.status_code == 200, r.text
    return sign_in


def emails() -> list[str]:
    with TestingSessionLocal() as db:
        return list(db.scalars(select(User.email).order_by(User.id)))


def test_google_signs_in_to_the_account_it_already_has(client, google, sent_emails):
    h = make_user(client, "ali.raza@gmail.com")
    verify_email(client, h, sent_emails)
    google("aliraza@gmail.com")
    google("aliraza@gmail.com")
    assert emails() == ["ali.raza@gmail.com"]


def test_google_does_not_join_an_account_nobody_proved_is_theirs(client, google):
    """Anyone could have opened it, and they know its password."""
    make_user(client, "ali.raza@gmail.com")
    google("aliraza@gmail.com")
    assert len(emails()) == 2


def test_deleting_an_account_frees_its_mailbox(client):
    h = make_user(client, "ali@gmail.com")
    client.request("DELETE", f"{P}/users/me", headers=h, json={"password": "password123"})
    assert register(client, "a.li@gmail.com").status_code == 201
    assert login(client, "a.li@gmail.com")


def test_a_suspension_does_not_outlive_its_owners_account(client, admin, owner):
    b = complete_business(client, owner)
    suspend(client, admin, b["id"])
    client.request("DELETE", f"{P}/users/me", headers=owner, json={"password": "password123"})
    with TestingSessionLocal() as db:
        [stone] = db.scalars(select(Tombstone))
        assert stone.owner_id is None and stone.reason.value == "suspended"
