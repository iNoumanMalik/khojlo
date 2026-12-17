"""Moderation notices show the real case, arrive live when the app is open, and a ban or
suspension ends an open session at once (user-reported bugs 2, 5 and 7, 17 Dec 2026)."""
import pytest
from starlette.websockets import WebSocketDisconnect

from app.models.business import Offer
from app.models.moderation import ModerationReason
from app.models.user import User
from app.services import moderation_service as ms
from tests.conftest import TestingSessionLocal
from tests.moderation_support import P, complete_business, make_admin, make_user, user_id
from tests.test_admin import report_review, write_review
from tests.test_chat import token_of


@pytest.fixture
def admin(client):
    return make_admin(client)


@pytest.fixture
def owner(client):
    return make_user(client, "owner@khojlo.app", role="business_owner", name="Sara Owner")


@pytest.fixture
def business(client, owner):
    return complete_business(client, owner)


@pytest.fixture
def ali(client):
    return make_user(client, "ali@khojlo.app", name="Ali Raza")


@pytest.fixture
def zara(client):
    return make_user(client, "zara@khojlo.app", name="Zara Khan")


def latest(client, headers) -> dict:
    return client.get(f"{P}/notifications", headers=headers).json()["items"][0]


def connect(client, headers):
    socket = client.websocket_connect(f"{P}/ws")
    ws = socket.__enter__()
    ws.send_json({"type": "auth", "token": token_of(headers)})
    assert ws.receive_json() == {"type": "ready"}
    return socket, ws


# ─────────────── the case behind a notice (bug 5) ───────────────
def test_a_warning_opens_its_case_with_the_moderators_note(client, admin, ali, zara):
    r = client.post(f"{P}/admin/users/{user_id(client, ali)}/action", headers=admin,
                    json={"action": "warn", "reason": "harassment",
                          "note": "Your messages to Chai Corner were insulting."})
    assert r.status_code == 200, r.text

    n = latest(client, ali)
    assert n["title"] == "A warning from Khojlo"
    assert n["route"] == f"/notices/{n['id']}"  # not the Community Guidelines any more

    detail = client.get(f"{P}/notifications/{n['id']}", headers=ali).json()
    case = detail["details"]
    assert case["note"] == "Your messages to Chai Corner were insulting."
    assert case["reason"] == "Harassment, hate or threats"
    assert case["what"] == "Your Khojlo account"
    assert case["link"] == ""  # the screen always offers the guidelines itself
    assert detail["is_read"] is True  # opening it reads it

    # Only its recipient can open it.
    assert client.get(f"{P}/notifications/{n['id']}", headers=zara).status_code == 404


def test_a_removed_review_shows_its_words_and_reporters_see_what_they_reported(
        client, admin, business, ali, zara):
    review_id = write_review(client, ali, business["id"], comment="Rude staff, cold food")
    report_review(client, zara, review_id, "offensive")
    client.post(f"{P}/admin/reports/review/{review_id}/resolve", headers=admin, json={
        "decision": "uphold", "reason": "harassment", "note": "Name-calling the staff"})

    authors = client.get(f"{P}/notifications/{latest(client, ali)['id']}", headers=ali).json()
    assert authors["details"]["excerpt"] == "Rude staff, cold food"
    assert authors["details"]["note"] == "Name-calling the staff"
    assert authors["details"]["what"].startswith("Your review of ")

    n = latest(client, zara)
    assert n["title"] == "Thanks for your report"
    reporters = client.get(f"{P}/notifications/{n['id']}", headers=zara).json()["details"]
    assert reporters["action"] == "report_outcome"
    assert reporters["what"] == f"A review of {business['name']}"
    assert reporters["excerpt"] == "Rude staff, cold food"
    assert "note" not in reporters or reporters["note"] == ""  # the note was for the author


def test_an_offer_notice_still_links_to_the_offers(client, admin, owner, business):
    r = client.post(f"{P}/businesses/{business['id']}/offers", headers=owner, json={
        "title": "Free fries", "deal_text": "Free fries", "start_date": "2026-12-01"})
    assert r.status_code in (200, 201), r.text
    db = TestingSessionLocal()
    try:
        offer = db.get(Offer, r.json()["id"])
        moderator = db.query(User).filter(User.email == "admin@khojlo.app").one()
        ms.deactivate_offer(db, moderator, offer, ModerationReason.fake,
                            "The fries aren't free")
        db.commit()
    finally:
        db.close()
    case = client.get(f"{P}/notifications/{latest(client, owner)['id']}", headers=owner).json()
    assert case["details"]["link"] == f"/offers/{business['id']}"
    assert case["details"]["link_label"] == "Open your offers"
    assert case["details"]["excerpt"] == "Free fries"
    assert case["details"]["note"] == "The fries aren't free"


def test_settings_still_answer_beside_the_new_path(client, ali):
    assert client.get(f"{P}/notifications/preferences", headers=ali).status_code == 200
    assert client.get(f"{P}/notifications/unread-count", headers=ali).status_code == 200


# ─────────────── live pop-ups while the app is open (bug 2) ───────────────
def test_an_open_app_gets_the_notice_live_instead_of_a_push(client, admin, ali, pushes):
    client.put(f"{P}/notifications/devices", headers=ali,
               json={"token": "ali-phone-token-1", "platform": "android"})
    socket, ws = connect(client, ali)
    try:
        client.post(f"{P}/admin/users/{user_id(client, ali)}/action", headers=admin,
                    json={"action": "warn", "reason": "spam"})
        event = ws.receive_json()
    finally:
        socket.__exit__(None, None, None)
    assert event["type"] == "notification.new"
    assert event["notification"]["title"] == "A warning from Khojlo"
    assert event["notification"]["route"] == f"/notices/{event['notification']['id']}"
    assert pushes.sent == []  # the pop-up is enough: no push on top


def test_a_closed_app_still_gets_a_push(client, admin, ali, pushes):
    client.put(f"{P}/notifications/devices", headers=ali,
               json={"token": "ali-phone-token-1", "platform": "android"})
    client.post(f"{P}/admin/users/{user_id(client, ali)}/action", headers=admin,
                json={"action": "warn", "reason": "spam"})
    assert pushes.titles() == ["A warning from Khojlo"]


# ─────────────── a ban ends the session at once (bug 7) ───────────────
@pytest.mark.parametrize("action", ["ban", "suspend"])
def test_banning_an_open_app_tells_it_why_and_closes_it(client, admin, ali, action):
    socket, ws = connect(client, ali)
    try:
        client.post(f"{P}/admin/users/{user_id(client, ali)}/action", headers=admin,
                    json={"action": action, "reason": "scam", "days": 3,
                          "note": "Asked customers to pay in advance."})
        event = ws.receive_json()
        while event["type"] == "notification.new":  # a suspension notice comes first
            event = ws.receive_json()
        assert event["type"] == "account.blocked"
        assert "Asked customers to pay in advance." in event["message"]
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 4403  # the app must not reconnect
    finally:
        socket.__exit__(None, None, None)


def test_the_block_message_carries_the_moderators_note(client, admin, ali):
    client.post(f"{P}/admin/users/{user_id(client, ali)}/action", headers=admin,
                json={"action": "suspend", "reason": "spam", "days": 2,
                      "note": "Posting the same ad in every chat."})
    r = client.get(f"{P}/users/me", headers=ali)
    assert r.status_code == 403
    assert r.headers["X-Account-Status"] == "blocked"
    assert r.json()["detail"].endswith("Note from Khojlo’s moderators: Posting the same ad "
                                       "in every chat.")
    assert "2 days" not in r.json()["detail"]  # the log's own words stay in the log


def test_a_block_without_a_note_says_only_why(client, admin, ali):
    client.post(f"{P}/admin/users/{user_id(client, ali)}/action", headers=admin,
                json={"action": "ban", "reason": "spam", "hide_reviews": True})
    detail = client.get(f"{P}/users/me", headers=ali).json()["detail"]
    assert "Note from" not in detail and "Hid" not in detail
