"""Timing measurements for OB-2 (search) and OB-5 (chat delivery), run against the real backend code.

Run from backend/:  .venv/Scripts/python -m pytest <this file> -s -p tests.conftest --import-mode=importlib
In-process TestClient and in-memory SQLite, so network latency is not included.
"""
import statistics
import time

from app.api.deps import get_now
from app.main import app
from tests.conftest import auth  # noqa: F401
from tests.factories import FROZEN_NOW, make_many
from tests.test_chat import ali, business, open_chat, owner, send, token_of  # noqa: F401
from tests.test_realtime import connect
from tests.test_search import search

P = "/api/v1"


def summarise(label, xs):
    xs = sorted(xs)
    p95 = xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]
    print(f"BENCH {label}: n={len(xs)} median={statistics.median(xs)*1000:.1f} ms  "
          f"p95={p95*1000:.1f} ms  max={xs[-1]*1000:.1f} ms")


def test_search_timing(client):
    make_many(500)
    app.dependency_overrides[get_now] = lambda: FROZEN_NOW
    queries = {
        "keyword": {"q": "coffee"},
        "combined": {"q": "coffee cake", "open_now": "true", "lat": 33.72, "lng": 73.07,
                     "radius_km": 10, "sort": "distance"},
        "filters": {"min_rating": 3.5, "open_now": "true", "sort": "rating"},
    }
    search(client, queries["keyword"])  # warm-up
    for name, params in queries.items():
        runs = []
        for _ in range(30):
            t = time.perf_counter()
            r = search(client, params)
            runs.append(time.perf_counter() - t)
        assert r["total"] > 0
        summarise(f"search/{name} (500 businesses)", runs)


def test_chat_delivery_timing(client, business, ali, owner):
    chat = open_chat(client, ali, business)
    socket, ws = connect(client, owner)
    runs = []
    try:
        for i in range(40):
            t = time.perf_counter()
            send(client, ali, chat["id"], f"Message {i}")
            event = ws.receive_json()
            runs.append(time.perf_counter() - t)
            assert event["type"] == "message.new"
    finally:
        socket.__exit__(None, None, None)
    summarise("chat send to live delivery", runs)
