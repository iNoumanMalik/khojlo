"""Home stays quick on a remote database: few queries, and shared numbers remembered.

The team's database is about 0.2 seconds away, so each query on Home is felt. These fail
if one creeps back in, most easily as one query per business.
"""
from contextlib import contextmanager

import pytest
from sqlalchemy import event

from app.core import ttl_cache
from app.db import seed as seed_module
from app.services.recs import covisit
from tests.conftest import TestingSessionLocal, engine

P = "/api/v1"


@contextmanager
def counted():
    seen = []

    def note(conn, cursor, statement, *_):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", note)


@pytest.fixture
def customer(client, monkeypatch):
    monkeypatch.setattr(seed_module, "INCLUDE_PHOTOS", False)
    db = TestingSessionLocal()
    seed_module.seed(db)
    db.close()
    r = client.post(f"{P}/auth/login", json={"email": seed_module.CUSTOMER_EMAIL,
                                             "password": seed_module.DEMO_PASSWORD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def reads(client, headers):
    with counted() as seen:
        r = client.get(f"{P}/feed?seed=7", headers=headers)
    assert r.status_code == 200
    return [s for s in seen if s.lstrip().upper().startswith("SELECT")], r.json()


def test_home_needs_few_queries(client, customer, monkeypatch):
    monkeypatch.setattr(ttl_cache, "TTL_SECONDS", 60)
    covisit.clear_cache()
    reads(client, customer)  # fills the caches
    warm, body = reads(client, customer)
    assert len(body["sections"]) >= 4 and body["campaigns"] and body["categories"]
    assert len(warm) <= 11, "\n".join(warm)

    ttl_cache.clear()
    cold, _ = reads(client, customer)
    assert len(cold) <= 18, "\n".join(cold)


def test_remembered_numbers_expire(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(ttl_cache, "TTL_SECONDS", 60)
    monkeypatch.setattr(ttl_cache.time, "monotonic", lambda: clock[0])
    made = []

    def make():
        made.append(1)
        return len(made)

    assert [ttl_cache.remember("k", make), ttl_cache.remember("k", make)] == [1, 1]
    assert [ttl_cache.due("job"), ttl_cache.due("job")] == [True, False]
    clock[0] += 61
    assert ttl_cache.remember("k", make) == 2
    assert ttl_cache.due("job")


def test_a_suspended_place_leaves_the_spotlight_at_once(client, customer, monkeypatch):
    """Remembering trust for a minute never keeps a place that lost its badge up there."""
    monkeypatch.setattr(ttl_cache, "TTL_SECONDS", 60)
    _, body = reads(client, customer)
    featured = body["sections"][0]["businesses"][0]["id"]
    from app.models.business import BusinessProfile

    db = TestingSessionLocal()
    db.get(BusinessProfile, featured).is_verified = False
    db.commit()
    db.close()
    _, body = reads(client, customer)
    assert body["sections"][0]["businesses"][0]["id"] != featured
