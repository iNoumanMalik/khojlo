import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

from app.core import ttl_cache
from app.core.config import settings
from app.core.database import Base, get_db
from app.core.privacy import PRIVACY_POLICY_VERSION
from app.main import app

# The startup schema check would connect to the real DATABASE_URL; tests use SQLite below.
settings.SCHEMA_CHECK_ON_STARTUP = False
# Test accounts are seconds old. The tests of these limits switch them back on.
settings.REVIEW_MIN_ACCOUNT_HOURS = settings.REVIEW_DAILY_LIMIT = 0
settings.REVIEW_NEEDS_VERIFIED_EMAIL = False
# Whatever a developer's own .env says.
settings.ONE_ACCOUNT_PER_MAILBOX = True

# In-memory SQLite by default: fast, and nothing to install. Set TEST_DATABASE_URL to run on
# PostgreSQL, which refuses some queries SQLite accepts. Every table in it is dropped, so it
# must be a throwaway database on this computer whose name ends in "_test".
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
if TEST_DATABASE_URL:
    _url = make_url(TEST_DATABASE_URL)
    if _url.host not in ("localhost", "127.0.0.1") or not (_url.database or "").endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL must be a local database named like khojlo_r2_test")
    engine = create_engine(_url, poolclass=NullPool,
                           connect_args={"options": "-c lock_timeout=10000"})
else:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _sqlite_foreign_keys(dbapi_connection, _):
        """Enforce foreign keys (and their ON DELETE rules) like PostgreSQL does."""
        dbapi_connection.execute("PRAGMA foreign_keys=ON")


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(autouse=True)
def _schema():
    Base.metadata.create_all(bind=engine)
    yield
    if TEST_DATABASE_URL:  # a test that left a session open would lock the tables
        with engine.connect() as db:
            db.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                            "WHERE datname = current_database() AND pid <> pg_backend_pid()"))
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(autouse=True)
def _no_ttl_cache(monkeypatch):
    """Home remembers shared numbers for a minute; tests want every change to show at once."""
    monkeypatch.setattr("app.core.ttl_cache.TTL_SECONDS", 0)
    ttl_cache.clear()


@pytest.fixture(autouse=True)
def _no_real_smtp(monkeypatch):
    """backend/.env may hold real SMTP credentials. Tests must never send real email (the
    admin tests emailed dummy addresses, which bounced into the developer's Gmail)."""
    monkeypatch.setattr(settings, "SMTP_HOST", None)

    def _blocked(*args, **kwargs):
        raise AssertionError("A test tried to open a real SMTP connection")

    monkeypatch.setattr("smtplib.SMTP", _blocked)
    monkeypatch.setattr("smtplib.SMTP_SSL", _blocked)


@pytest.fixture(autouse=True)
def sent_emails(monkeypatch):
    """Registration/OTP flows send email in a background task — capture instead of hitting
    real SMTP, and let tests assert on the code that would have been emailed.
    """
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        "app.services.otp_service.send_verify_email_otp",
        lambda to, code: sent.append(("verify_email", to, code)),
    )
    monkeypatch.setattr(
        "app.services.otp_service.send_password_reset_otp",
        lambda to, code: sent.append(("reset_password", to, code)),
    )
    return sent


@pytest.fixture(autouse=True)
def _outside_request_sessions(monkeypatch):
    """WebSocket events and background push jobs open their own sessions: use SQLite too."""
    monkeypatch.setattr("app.core.database.session_factory", TestingSessionLocal)


class RecordingSender:
    """Stands in for Firebase: records each push instead of sending it."""

    def __init__(self):
        self.sent: list[tuple[list[str], object]] = []
        # Tokens to report back as no longer valid (as FCM would).
        self.invalid: set[str] = set()

    def send(self, tokens, message):
        from app.services.push import SendResult

        self.sent.append((list(tokens), message))
        return SendResult(sent=len(tokens), invalid=[t for t in tokens if t in self.invalid])

    def titles(self) -> list[str]:
        return [message.title for _, message in self.sent]


@pytest.fixture(autouse=True)
def pushes(monkeypatch):
    sender = RecordingSender()
    monkeypatch.setattr("app.services.push.get_sender", lambda: sender)
    return sender


@pytest.fixture
def client():
    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register(client, email, role="customer", **extra):
    payload = {
        "full_name": extra.get("full_name", "Test User"),
        "email": email,
        "password": "password123",
        "role": role,
        "interests": extra.get("interests", []),
        "privacy_policy_version": extra.get("privacy_policy_version", PRIVACY_POLICY_VERSION),
    }
    return client.post("/api/v1/auth/register", json=payload)


def login(client, email):
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _reset_login_limits():
    """Failed sign-ins are counted in memory: keep one test's failures from locking out the next."""
    from app.api import auth as auth_api

    auth_api.login_limiter.clear()
    auth_api.login_ip_limiter.clear()
    yield
    auth_api.login_limiter.clear()
    auth_api.login_ip_limiter.clear()


@pytest.fixture(autouse=True)
def _no_demo_photos(monkeypatch):
    """The seed's demo photos take a while to process; only the photo test turns them on."""
    monkeypatch.setattr("app.db.seed.INCLUDE_PHOTOS", False)


@pytest.fixture(autouse=True)
def _reset_personalization_state():
    """Module 10 keeps the co-visitation table and the event limiter in memory."""
    from app.api import activity as activity_api
    from app.services.recs import covisit

    covisit.clear_cache()
    activity_api.event_limiter.clear()
    yield
    covisit.clear_cache()
    activity_api.event_limiter.clear()
