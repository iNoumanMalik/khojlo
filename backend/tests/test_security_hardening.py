"""Quick-fix hardening: the SECRET_KEY guard and production docs."""
import logging

import pytest
from fastapi.testclient import TestClient

from app.core.config import DEFAULT_SECRET_KEY, Settings, check_secret_key
from app.main import create_app

STRONG_KEY = "k" * 48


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
