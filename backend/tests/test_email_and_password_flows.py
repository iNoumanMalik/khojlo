import pytest

from app.models.user import User
from tests.conftest import TestingSessionLocal, auth, login, register

PREFIX = "/api/v1"


def _code_for(sent_emails, purpose, email):
    matches = [c for p, to, c in sent_emails if p == purpose and to == email]
    assert matches, f"no {purpose} email captured for {email}"
    return matches[-1]


def test_new_user_is_unverified_and_gets_otp_email(client, sent_emails):
    r = register(client, "verify@khojlo.app")
    assert r.status_code == 201, r.text
    assert r.json()["is_verified"] is False
    assert _code_for(sent_emails, "verify_email", "verify@khojlo.app")


def test_verify_email_wrong_then_right_code(client, sent_emails):
    register(client, "verify2@khojlo.app")
    token = login(client, "verify2@khojlo.app")
    code = _code_for(sent_emails, "verify_email", "verify2@khojlo.app")

    bad = client.post(
        f"{PREFIX}/auth/email/verify", headers=auth(token), json={"code": "000000"}
    )
    assert bad.status_code == 400

    good = client.post(
        f"{PREFIX}/auth/email/verify", headers=auth(token), json={"code": code}
    )
    assert good.status_code == 200, good.text
    assert good.json()["is_verified"] is True


def test_resend_verification_is_rate_limited(client):
    register(client, "verify3@khojlo.app")
    token = login(client, "verify3@khojlo.app")
    resend = client.post(f"{PREFIX}/auth/email/verify/send", headers=auth(token))
    assert resend.status_code == 429


def test_forgot_password_unknown_email_is_generic(client, sent_emails):
    r = client.post(f"{PREFIX}/auth/password/forgot", json={"email": "nobody@khojlo.app"})
    assert r.status_code == 200
    assert "expires_in_minutes" in r.json()
    assert not sent_emails


def test_forgot_password_full_flow(client, sent_emails):
    register(client, "reset@khojlo.app")
    r = client.post(f"{PREFIX}/auth/password/forgot", json={"email": "reset@khojlo.app"})
    assert r.status_code == 200
    code = _code_for(sent_emails, "reset_password", "reset@khojlo.app")

    bad = client.post(
        f"{PREFIX}/auth/password/forgot/verify",
        json={"email": "reset@khojlo.app", "code": "111111"},
    )
    assert bad.status_code == 400

    ok = client.post(
        f"{PREFIX}/auth/password/forgot/verify",
        json={"email": "reset@khojlo.app", "code": code},
    )
    assert ok.status_code == 200, ok.text
    reset_token = ok.json()["reset_token"]

    reset = client.post(
        f"{PREFIX}/auth/password/reset",
        json={"reset_token": reset_token, "new_password": "newpassword456"},
    )
    assert reset.status_code == 200

    # old password no longer works, new one does
    old = client.post(
        f"{PREFIX}/auth/login", json={"email": "reset@khojlo.app", "password": "password123"}
    )
    assert old.status_code == 401
    new = client.post(
        f"{PREFIX}/auth/login", json={"email": "reset@khojlo.app", "password": "newpassword456"}
    )
    assert new.status_code == 200


def test_reset_password_rejects_garbage_token(client):
    r = client.post(
        f"{PREFIX}/auth/password/reset",
        json={"reset_token": "not-a-real-token", "new_password": "whatever123"},
    )
    assert r.status_code == 401


@pytest.fixture
def db():
    with TestingSessionLocal() as session:
        yield session


# ─────────────── capital letters in an email don't matter ───────────────
def test_sign_up_stores_the_email_in_small_letters(client, sent_emails):
    r = register(client, "Ali.Khan@Example.com")
    assert r.status_code == 201, r.text
    assert r.json()["email"] == "ali.khan@example.com"
    assert _code_for(sent_emails, "verify_email", "ali.khan@example.com")
    assert register(client, "ALI.KHAN@example.com").status_code == 409


def test_sign_in_ignores_capital_letters(client):
    register(client, "sara@khojlo.app")
    assert login(client, "Sara@Khojlo.App")
    form = client.post(f"{PREFIX}/auth/login/form",
                       data={"username": " SARA@khojlo.app ", "password": "password123"})
    assert form.status_code == 200, form.text


def test_forgot_password_ignores_capital_letters(client, sent_emails):
    register(client, "reset.case@khojlo.app")
    r = client.post(f"{PREFIX}/auth/password/forgot", json={"email": "Reset.Case@khojlo.app"})
    assert r.status_code == 200
    code = _code_for(sent_emails, "reset_password", "reset.case@khojlo.app")
    r = client.post(f"{PREFIX}/auth/password/forgot/verify",
                    json={"email": "RESET.CASE@khojlo.app", "code": code})
    assert r.status_code == 200, r.text


def test_an_account_saved_with_capitals_before_the_fix_still_works(client, db, sent_emails):
    register(client, "old.one@khojlo.app")
    db.query(User).filter_by(email="old.one@khojlo.app").one().email = "Old.One@khojlo.app"
    db.commit()
    assert login(client, "old.one@khojlo.app")
    assert login(client, "Old.One@khojlo.app")
    assert register(client, "old.one@khojlo.app").status_code == 409
    client.post(f"{PREFIX}/auth/password/forgot", json={"email": "old.one@khojlo.app"})
    assert _code_for(sent_emails, "reset_password", "Old.One@khojlo.app")


def test_google_finds_the_account_whatever_the_capitals(client, db, monkeypatch):
    register(client, "g.user@khojlo.app")
    monkeypatch.setattr("app.api.auth.verify_google_id_token",
                        lambda _: {"sub": "g-1", "email": "G.User@Khojlo.app", "name": "G"})
    assert client.post(f"{PREFIX}/auth/google", json={"id_token": "x"}).status_code == 200
    assert [u.email for u in db.query(User).filter(User.email.ilike("g.user@%"))] \
        == ["g.user@khojlo.app"]
