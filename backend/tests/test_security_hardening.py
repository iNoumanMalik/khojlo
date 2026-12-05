"""Quick-fix hardening: sign-in throttling, the SECRET_KEY guard and production docs."""
import logging

import pytest
from fastapi.testclient import TestClient

from app.api import auth as auth_api
from app.core.config import DEFAULT_SECRET_KEY, Settings, check_secret_key
from app.core.rate_limit import FailureLimiter
from app.main import create_app
from tests.conftest import register

PREFIX = "/api/v1"
STRONG_KEY = "k" * 48


def bad_login(client, email="owner@khojlo.app"):
    return client.post(f"{PREFIX}/auth/login", json={"email": email, "password": "wrong-password"})


def good_login(client, email="owner@khojlo.app"):
    return client.post(f"{PREFIX}/auth/login", json={"email": email, "password": "password123"})


# ───────────────────────────── sign-in throttling ─────────────────────────────


def test_repeated_failures_lock_the_sign_in(client):
    register(client, "owner@khojlo.app")
    assert [bad_login(client).status_code for _ in range(5)] == [401] * 5

    locked = bad_login(client)
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0
    assert "Too many failed sign-in attempts" in locked.json()["detail"]


def test_correct_password_is_refused_during_a_lockout(client):
    register(client, "owner@khojlo.app")
    for _ in range(5):
        bad_login(client)
    assert good_login(client).status_code == 429


def test_a_successful_sign_in_clears_the_count(client):
    register(client, "owner@khojlo.app")
    for _ in range(4):
        bad_login(client)
    assert good_login(client).status_code == 200
    # Four more wrong tries are fine again: the earlier four no longer count.
    assert [bad_login(client).status_code for _ in range(4)] == [401] * 4


def test_the_lockout_is_per_email(client):
    register(client, "owner@khojlo.app")
    register(client, "other@khojlo.app")
    for _ in range(6):
        bad_login(client)
    assert good_login(client, "other@khojlo.app").status_code == 200


def test_unknown_emails_are_counted_like_real_ones(client):
    # The lockout must not reveal which emails have accounts.
    codes = [bad_login(client, "nobody@khojlo.app").status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_the_email_is_matched_ignoring_case(client):
    register(client, "owner@khojlo.app")
    for _ in range(5):
        bad_login(client, "Owner@Khojlo.app")
    assert bad_login(client, "owner@khojlo.app").status_code == 429


def test_one_address_trying_many_emails_is_locked(client, monkeypatch):
    monkeypatch.setattr(auth_api, "login_ip_limiter", FailureLimiter(3, 900))
    assert [bad_login(client, f"user{i}@khojlo.app").status_code for i in range(3)] == [401] * 3
    assert bad_login(client, "user99@khojlo.app").status_code == 429


def test_the_swagger_form_endpoint_shares_the_limit(client):
    register(client, "owner@khojlo.app")
    for _ in range(5):
        bad_login(client)
    r = client.post(
        f"{PREFIX}/auth/login/form", data={"username": "owner@khojlo.app", "password": "password123"}
    )
    assert r.status_code == 429


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_failure_limiter_window_and_retry_after():
    clock = FakeClock()
    limiter = FailureLimiter(2, 60, clock=clock)
    assert limiter.retry_after("k") == 0
    limiter.record("k")
    assert limiter.retry_after("k") == 0
    clock.now += 10
    limiter.record("k")
    assert limiter.retry_after("k") == 50  # the first failure leaves the window in 50 s
    clock.now += 51
    assert limiter.retry_after("k") == 0  # one failure left: under the limit again
    limiter.reset("k")
    limiter.record("k")
    assert limiter.retry_after("k") == 0


def test_failure_limiter_stays_bounded_under_a_flood_of_keys():
    clock = FakeClock()
    limiter = FailureLimiter(5, 60, clock=clock, max_keys=10)
    for i in range(10):
        limiter.record(i)
    clock.now += 61  # all ten expire
    limiter.record("fresh")
    assert len(limiter._hits) == 1


# ───────────────────────────── SECRET_KEY guard ─────────────────────────────


def settings_for(environment, secret_key, **extra):
    return Settings(ENVIRONMENT=environment, SECRET_KEY=secret_key, **extra)


@pytest.mark.parametrize("key", [DEFAULT_SECRET_KEY, "short", ""])
def test_placeholder_and_short_keys_are_insecure(key):
    assert settings_for("development", key).insecure_secret_key


def test_a_long_random_key_is_fine():
    assert not settings_for("production", STRONG_KEY).insecure_secret_key


def test_production_refuses_an_insecure_key():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        check_secret_key(settings_for("production", DEFAULT_SECRET_KEY))
    with pytest.raises(RuntimeError):
        check_secret_key(settings_for("Production", "too-short"))


def test_development_only_warns(caplog):
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        check_secret_key(settings_for("development", DEFAULT_SECRET_KEY))
    assert "SECRET_KEY" in caplog.text


def test_a_strong_key_is_silent(caplog):
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        check_secret_key(settings_for("production", STRONG_KEY))
    assert caplog.text == ""


def test_the_server_will_not_start_in_production_with_the_placeholder_key():
    app = create_app(settings_for("production", DEFAULT_SECRET_KEY))
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        with TestClient(app):
            pass


def test_the_server_starts_in_production_with_a_strong_key():
    cfg = settings_for("production", STRONG_KEY, SCHEMA_CHECK_ON_STARTUP=False)
    with TestClient(create_app(cfg)) as c:
        assert c.get("/health").json() == {"status": "ok"}


# ───────────────────────────── /docs in production ─────────────────────────────


def test_production_serves_no_api_docs():
    c = TestClient(create_app(settings_for("production", STRONG_KEY)))
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert c.get(path).status_code == 404, path
    assert "docs" not in c.get("/").json()
    assert c.get("/health").status_code == 200


def test_development_still_serves_the_api_docs():
    c = TestClient(create_app(settings_for("development", STRONG_KEY)))
    assert c.get("/docs").status_code == 200
    assert c.get("/openapi.json").status_code == 200
    assert c.get("/").json()["docs"] == "/docs"
