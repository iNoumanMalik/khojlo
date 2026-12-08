"""Module 10: personalised feed, activity log and "not interested" (SRS FR-22, FR-34, BR-24,
SEC-11)."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, select

from app.models.activity import EventKind, UserEvent
from app.models.business import BusinessProfile, Category
from app.models.engagement import BusinessView
from app.models.moderation import BusinessReport, BusinessReportReason
from app.models.user import User, UserRole
from app.services.recs import covisit, events, rerank
from app.services.recs.feed import listed_businesses
from app.services.recs.profile import (
    POINTS,
    Action,
    TasteProfile,
    build_profile,
    decay,
    search_categories,
)
from app.services.recs.reasons import EXPLORE, reason
from app.services.recs.scorer import WEIGHTS, Context, Scored, score_all, weights_for
from tests.conftest import TestingSessionLocal, auth, login, register

P = "/api/v1"
NOW = datetime.now(timezone.utc)
F7 = (33.7215, 73.0527)
# slug → group, as in the real catalogue (the "because you saved" row uses groups).
CATEGORIES = {"cafes": "Food & Drink", "gym": "Health & Beauty", "tailors": "Shopping",
              "bakeries": "Food & Drink", "books": "Shopping", "pets": "Services"}


# ───────────────────────── fixtures ─────────────────────────

@pytest.fixture
def world():
    """Owner-free catalogue: 3 cafés, 3 gyms, 2 tailors, 2 bakeries, 1 bookshop, 1 pet shop.
    Ages vary so some are "new" (≤ 30 days)."""
    db = TestingSessionLocal()
    owner = User(email="w-owner@khojlo.app", full_name="Owner", role=UserRole.business_owner)
    db.add(owner)
    db.flush()
    cats = {}
    for i, (slug, group) in enumerate(CATEGORIES.items()):
        cats[slug] = Category(slug=slug, name=slug.title(), sort_order=i, keywords="",
                              group_name=group)
        db.add(cats[slug])
    db.flush()
    spec = [
        ("Brew One", "cafes", 200), ("Brew Two", "cafes", 150), ("Brew Three", "cafes", 3),
        ("Iron One", "gym", 300), ("Iron Two", "gym", 100), ("Iron Three", "gym", 5),
        ("Stitch One", "tailors", 400), ("Stitch Two", "tailors", 10),
        ("Bake One", "bakeries", 250), ("Bake Two", "bakeries", 20),
        ("Pages", "books", 2), ("Paws", "pets", 365),
    ]
    ids = {}
    for i, (name, slug, age) in enumerate(spec):
        b = BusinessProfile(
            owner_id=owner.id, category_id=cats[slug].id, name=name,
            latitude=F7[0] + 0.01 * i, longitude=F7[1], rating=4.0 + (i % 5) / 10,
            review_count=3 + i, view_count=10 * (12 - i), save_count=12 - i,
            created_at=NOW - timedelta(days=age),
        )
        db.add(b)
        db.flush()
        ids[name] = b.id
    db.commit()
    db.close()
    return ids


@pytest.fixture
def ayesha(client):
    register(client, "ayesha@khojlo.app", full_name="Ayesha Khan")
    return auth(login(client, "ayesha@khojlo.app"))


def feed(client, headers=None, **params):
    params.setdefault("seed", 1)
    r = client.get(f"{P}/feed", headers=headers or {}, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def rows(body) -> dict[str, list[int]]:
    return {s["key"]: [b["id"] for b in s["businesses"]] for s in body["sections"]}


def all_ids(body) -> set[int]:
    return {i for ids in rows(body).values() for i in ids}


def save(client, headers, business_id):
    r = client.post(f"{P}/businesses/{business_id}/save", headers=headers, json={"list_id": None})
    assert r.status_code == 200, r.text


def post_events(client, headers, *items):
    return client.post(f"{P}/activity/events", headers=headers, json={"events": list(items)})


# ───────────────────────── taste profile ─────────────────────────

def test_points_fade_with_a_two_week_half_life():
    assert decay(NOW, NOW) == 1
    assert decay(NOW - timedelta(days=14), NOW) == pytest.approx(0.5)
    assert decay(NOW - timedelta(days=28), NOW) == pytest.approx(0.25)


def _catalogue(world):
    db = TestingSessionLocal()
    businesses = listed_businesses(db)  # eager-loads what scoring reads
    db.close()
    return {b.id: b for b in businesses}


def forget_impressions():
    """Each feed load logs impressions, and three unclicked ones add fatigue. Tests that
    compare feeds clear them so only the change under test moves the ranking."""
    db = TestingSessionLocal()
    db.execute(delete(UserEvent).where(UserEvent.kind == EventKind.impression))
    db.commit()
    db.close()


def test_profile_adds_documented_points_per_action(world):
    cat = _catalogue(world)
    brew, iron, paws = world["Brew One"], world["Iron One"], world["Paws"]
    p = build_profile([
        Action("save", NOW, brew),
        Action("review_bad", NOW, iron),
        Action("view", NOW, paws), Action("view", NOW, paws), Action("view", NOW, paws),
        Action("view", NOW, paws), Action("view", NOW, paws),
        Action("less_category", NOW, category="tailors"),
    ], cat, NOW, interests=["books"])
    assert p.business[brew] == POINTS["save"][0]
    assert p.category["cafes"] == POINTS["save"][1]
    assert p.business[iron] == POINTS["review_bad"][0] and p.category["gym"] == -1
    assert p.business[paws] == 3  # five views, capped at three points
    assert p.category["books"] == 3 and p.interests == {"books"}
    assert "tailors" in p.fewer and p.category["tailors"] == -4
    assert p.yours == {brew, iron}  # saved and reviewed: theirs already
    assert p.latest_save == brew
    assert set(p.top_categories()) == {"cafes", "books"}
    assert 0 < p.confidence < 1


def test_unlisted_businesses_are_ignored(world):
    p = build_profile([Action("save", NOW, 999_999)], _catalogue(world), NOW)
    assert p.business == {} and p.confidence == 0


def test_search_counts_its_category_filter_or_words():
    cats = [Category(slug="cafes", name="Cafés", keywords="coffee, chai"),
            Category(slug="gym", name="Fitness & Gyms", keywords="")]
    assert search_categories("anything", {"category": ["gym"]}, cats) == {"gym"}
    assert search_categories("best coffee near me", {}, cats) == {"cafes"}
    assert search_categories("cheap gyms", None, cats) == {"gym"}
    assert search_categories("ok", None, cats) == set()


# ───────────────────────── co-visitation ─────────────────────────

def test_covisit_links_places_the_same_people_liked():
    table = covisit.similarity({
        1: {10: 3, 11: 3},  # two people saved both 10 and 11
        2: {10: 3, 11: 3},
        3: {10: 3, 12: 0.5},  # one person saved 10 and viewed 12
        4: {13: 3},  # alone: no pairs
    })
    assert table[10][11] == table[11][10]
    assert table[10][11] > table[10][12] > 0
    assert all(0 < v <= 1 for row in table.values() for v in row.values())
    assert 13 not in table


# ───────────────────────── scoring ─────────────────────────

def test_weights_sum_to_one_and_cold_start_leans_on_new_nearby_trending():
    assert sum(WEIGHTS.values()) == pytest.approx(1)
    cold = weights_for(TasteProfile())
    assert sum(cold.values()) == pytest.approx(1)
    assert cold["similar"] == 0 and cold["match"] == 0
    assert cold["fresh"] > WEIGHTS["fresh"]
    with_interests = weights_for(TasteProfile(interests={"cafes"}))
    assert with_interests["match"] == pytest.approx(WEIGHTS["match"] / 2)
    sure = weights_for(TasteProfile(confidence=1.0))
    assert sure == WEIGHTS


def test_every_feature_is_between_zero_and_one(world):
    cat = _catalogue(world)
    p = build_profile([Action("save", NOW, world["Brew One"])], cat, NOW, interests=["gym"])
    ctx = Context(now=NOW, origin=F7, trending={i: 0.5 for i in cat}, small={i: 0.5 for i in cat},
                  similar={world["Brew One"]: {world["Brew Two"]: 0.8}})
    for s in score_all(cat.values(), p, ctx):
        assert all(0 <= v <= 1 for v in s.features.values()), s.features
    by_name = {s.business.name: s for s in score_all(cat.values(), p, ctx)}
    assert by_name["Brew Two"].anchor == world["Brew One"]
    assert by_name["Brew Two"].features["similar"] == 1


def test_an_open_report_halves_the_new_boost(world):
    cat = _catalogue(world)
    new_id = world["Brew Three"]
    plain = Context(now=NOW)
    reported = Context(now=NOW, reported={new_id})
    [a] = [s for s in score_all(cat.values(), TasteProfile(), plain) if s.id == new_id]
    [b] = [s for s in score_all(cat.values(), TasteProfile(), reported) if s.id == new_id]
    assert b.features["fresh"] == pytest.approx(a.features["fresh"] / 2)


def test_fatigue_after_three_unclicked_impressions(world):
    cat = _catalogue(world)
    target = world["Paws"]
    seen = TasteProfile()
    seen.impressions[target] = 3
    before = {s.id: s.score for s in score_all(cat.values(), TasteProfile(), Context(now=NOW))}
    after = {s.id: s.score for s in score_all(cat.values(), seen, Context(now=NOW))}
    assert after[target] == pytest.approx(before[target] - 0.10)
    seen.touched_recently.add(target)
    again = {s.id: s.score for s in score_all(cat.values(), seen, Context(now=NOW))}
    assert again[target] == pytest.approx(before[target])


# ───────────────────────── re-ranking ─────────────────────────

def _fake(i: int, category: str, score: float, *, fresh=0.0, small=0.0) -> Scored:
    b = BusinessProfile(id=i, name=f"B{i}", created_at=NOW)
    b.category = Category(slug=category, name=category)
    return Scored(b, score, {"fresh": fresh, "small": small}, {})


def test_diversify_caps_a_category_at_two_in_any_six():
    ranked = [_fake(i, "cafes", 1 - i / 100) for i in range(6)] + \
             [_fake(10 + i, f"other{i}", 0.5) for i in range(12)]
    out = rerank.diversify(ranked)
    assert out[0].id == 0  # the best still leads
    assert sorted(s.id for s in out) == sorted(s.id for s in ranked)
    for start in range(len(out) - 5):
        window = [s.category for s in out[start:start + 6]]
        if any(s.category != "cafes" for s in out[start + 6:]) or start + 6 <= 12:
            assert window.count("cafes") <= 2, [s.category for s in out]


def test_every_fourth_slot_explores_and_input_is_unchanged():
    profile = TasteProfile(category={"cafes": 10})
    ranked = [_fake(i, "cafes", 1 - i / 100) for i in range(8)] + \
             [_fake(20 + i, "pets", 0.2, fresh=1.0) for i in range(3)]
    out = rerank.with_exploration(ranked, profile, random.Random(1))
    assert [s.explore for s in out[:8]] == [False, False, False, True] * 2
    assert all(out[i].category == "pets" for i in (3, 7))
    assert not any(s.explore for s in ranked)
    assert sorted(s.id for s in out) == sorted(s.id for s in ranked)


def test_reason_names_the_biggest_contribution(world):
    cat = _catalogue(world)
    b = cat[world["Brew Two"]]
    profile = TasteProfile(engaged={world["Brew One"]: "save"}, category={"cafes": 3})
    names = {world["Brew One"]: "Brew One"}
    similar = Scored(b, 0.5, {"similar": 1}, {"similar": 0.15, "match": 0.1},
                     anchor=world["Brew One"])
    assert reason(similar, profile, names, NOW) == "Because you saved Brew One"
    liked = Scored(b, 0.5, {"match": 1}, {"match": 0.3, "fresh": 0.1})
    assert reason(liked, profile, names, NOW) == "Because you like cafes"
    explore = Scored(b, 0.5, {}, {"match": 0.3}, explore=True)
    assert reason(explore, profile, names, NOW) == EXPLORE


# ───────────────────────── the feed ─────────────────────────

def add_places(world, *spec):
    """More places in `world` (name, category slug, age in days), for tests that need a
    bigger catalogue than For you can use up."""
    db = TestingSessionLocal()
    owner_id = db.scalar(select(User.id).where(User.email == "w-owner@khojlo.app"))
    for name, slug, age in spec:
        category_id = db.scalar(select(Category.id).where(Category.slug == slug))
        b = BusinessProfile(owner_id=owner_id, category_id=category_id, name=name,
                            latitude=F7[0], longitude=F7[1] + 0.01, rating=4.2, review_count=4,
                            created_at=NOW - timedelta(days=age))
        db.add(b)
        db.flush()
        world[name] = b.id
    db.commit()
    db.close()


def test_saving_a_cafe_personalises_the_feed(client, world, ayesha):
    add_places(world, ("Brew Four", "cafes", 90), ("Brew Five", "cafes", 120),
               ("Bake Three", "bakeries", 80), ("Bake Four", "bakeries", 60))
    # Bilal saved Brew One and two bakeries: "people who like Brew One also like…"
    register(client, "bilal@khojlo.app")
    bilal = auth(login(client, "bilal@khojlo.app"))
    for name in ("Brew One", "Bake One", "Bake Two", "Bake Three", "Bake Four"):
        save(client, bilal, world[name])
    save(client, ayesha, world["Brew One"])
    body = feed(client, ayesha, lat=F7[0], lng=F7[1])
    assert body["personalized"] is True and body["feed_id"]
    by_key = rows(body)
    assert "because_you_saved" in by_key
    because = next(s for s in body["sections"] if s["key"] == "because_you_saved")
    assert because["title"] == "Because you saved Brew One"
    assert because["businesses"][0]["category_slug"] == "cafes"
    assert because["businesses"][0]["reason"] == "Similar to Brew One"
    assert {b["reason"] for b in because["businesses"] if b["category_slug"] == "bakeries"} \
        == {"Liked by people who like Brew One"}
    assert world["Brew One"] not in by_key["for_you"]  # already theirs
    for section in body["sections"]:
        has_reason = [b["reason"] is not None for b in section["businesses"]]
        if section["key"] in ("trending", "nearby"):
            assert not any(has_reason)
        else:
            assert all(has_reason), section["key"]


def test_because_row_leaves_out_co_visits_from_unrelated_groups(client, world, ayesha):
    # Bilal saved Brew One with two gyms: a gym after a café is noise, not "similar".
    register(client, "bilal@khojlo.app")
    bilal = auth(login(client, "bilal@khojlo.app"))
    for name in ("Brew One", "Iron One", "Iron Two"):
        save(client, bilal, world[name])
    save(client, ayesha, world["Brew One"])
    body = feed(client, ayesha, lat=F7[0], lng=F7[1])
    because = [s for s in body["sections"] if s["key"] == "because_you_saved"]
    for section in because:
        assert {b["category_slug"] for b in section["businesses"]} <= {"cafes", "bakeries"}


def test_signed_out_feed_is_not_personal_and_logs_nothing(client, world):
    body = feed(client)
    assert body["personalized"] is False
    titles = {s["key"]: s["title"] for s in body["sections"]}
    assert titles["for_you"] == "Worth exploring"
    db = TestingSessionLocal()
    assert db.scalar(select(UserEvent.id)) is None
    db.close()


def test_same_seed_same_feed_and_no_repeats_across_personal_rows(client, world, ayesha):
    save(client, ayesha, world["Iron One"])
    assert rows(feed(client, ayesha, seed=5)) == rows(feed(client, ayesha, seed=5))
    for seed in range(8):
        by_key = rows(feed(client, ayesha, seed=seed))
        personal = [i for k, ids in by_key.items() if k not in ("trending", "nearby")
                    for i in ids]
        assert len(personal) == len(set(personal)), by_key


def test_hidden_place_disappears_everywhere_until_undo(client, world, ayesha):
    target = world["Brew One"]
    assert client.post(f"{P}/activity/hide", headers=ayesha,
                       json={"business_id": target}).status_code == 204
    for seed in range(5):
        assert target not in all_ids(feed(client, ayesha, seed=seed, lat=F7[0], lng=F7[1]))
    deck = client.get(f"{P}/feed/surprise", headers=ayesha).json()
    assert target not in [b["id"] for b in deck]
    assert client.delete(f"{P}/activity/hide/{target}", headers=ayesha).status_code == 204
    assert target in all_ids(feed(client, ayesha, lat=F7[0], lng=F7[1]))
    assert client.post(f"{P}/activity/hide", headers=ayesha,
                       json={"business_id": 999_999}).status_code == 404


def test_show_fewer_pushes_a_category_down(client, world, ayesha):
    def gym_positions():
        forget_impressions()
        body = client.get(f"{P}/feed", headers=ayesha, params={"seed": 3}).json()
        order = rows(body)["for_you"] + rows(body)["more_for_you"]
        gyms = {world["Iron One"], world["Iron Two"], world["Iron Three"]}
        return [i for i, b in enumerate(order) if b in gyms]

    before = gym_positions()
    r = client.post(f"{P}/activity/show-fewer", headers=ayesha, json={"category_slug": "gym"})
    assert r.status_code == 204
    after = gym_positions()
    assert sum(after) > sum(before)
    assert client.post(f"{P}/activity/show-fewer", headers=ayesha,
                       json={"category_slug": "nope"}).status_code == 404
    assert client.delete(f"{P}/activity/show-fewer/gym", headers=ayesha).status_code == 204
    assert gym_positions() == before


def test_own_reported_and_unpublished_businesses_are_never_recommended(client, world, ayesha):
    db = TestingSessionLocal()
    me = db.scalar(select(User).where(User.email == "ayesha@khojlo.app"))
    mine = BusinessProfile(owner_id=me.id, name="Ayesha's Shop", created_at=NOW)
    hidden = db.get(BusinessProfile, world["Pages"])
    hidden.is_published = False
    db.add(mine)
    db.add(BusinessReport(business_id=world["Paws"], reporter_id=me.id,
                          reason=BusinessReportReason.scam))
    db.commit()
    mine_id = mine.id
    db.close()
    for seed in range(4):
        ids = all_ids(feed(client, ayesha, seed=seed, lat=F7[0], lng=F7[1]))
        assert mine_id not in rows(feed(client, ayesha, seed=seed))["for_you"]
        assert world["Pages"] not in ids and world["Paws"] not in ids


def test_for_you_keeps_one_in_four_for_new_or_less_known_places(client, world, ayesha):
    for name in ("Brew One", "Brew Two"):
        save(client, ayesha, world[name])
    for seed in range(5):
        body = feed(client, ayesha, seed=seed)
        listed = [b for s in body["sections"] if s["key"] in ("for_you", "more_for_you")
                  for b in s["businesses"]]
        explore = [b for b in listed if b["reason"] == EXPLORE]
        assert explore, listed
        assert all(b["category_slug"] != "cafes" for b in explore)


def test_more_pages_continue_the_ranking(client, world, ayesha):
    body = feed(client, ayesha, seed=9)
    first = rows(body).get("more_for_you", [])
    page = client.get(f"{P}/feed/more", headers=ayesha, params={"seed": 9, "page": 1}).json()
    assert not set(first) & {b["id"] for b in page}
    assert body["has_more"] == bool(page)
    assert all(b["reason"] for b in page)


# ───────────────────────── activity log ─────────────────────────

def test_events_are_stored_dropped_or_rejected(client, world, ayesha):
    r = post_events(client, ayesha,
                    {"kind": "tap", "business_id": world["Paws"], "surface": "for_you",
                     "position": 2, "feed_id": "abc123"},
                    {"kind": "dwell", "business_id": world["Paws"], "value": 99_999},
                    {"kind": "call", "business_id": 999_999})
    assert r.status_code == 200 and r.json() == {"stored": 2}
    db = TestingSessionLocal()
    dwell = db.scalar(select(UserEvent).where(UserEvent.kind == EventKind.dwell))
    assert dwell.value == events.MAX_DWELL_SECONDS
    db.close()
    assert post_events(client, ayesha, {"kind": "impression",
                                        "business_id": world["Paws"]}).status_code == 422
    assert post_events(client, ayesha, *[{"kind": "tap", "business_id": world["Paws"]}] * 51
                       ).status_code == 422
    assert client.post(f"{P}/activity/events", json={"events": []}).status_code == 401
    assert post_events(client, ayesha, {"kind": "tap", "business_id": world["Paws"],
                                        "surface": "Bad Surface!"}).status_code == 422


def test_event_rate_limit(client, world, ayesha, monkeypatch):
    from app.api import activity as activity_api
    from app.core.rate_limit import FailureLimiter

    monkeypatch.setattr(activity_api, "event_limiter", FailureLimiter(limit=3, window=600))
    tap = {"kind": "tap", "business_id": world["Paws"]}
    assert post_events(client, ayesha, tap, tap, tap).status_code == 200
    r = post_events(client, ayesha, tap)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0


def test_calls_and_time_on_a_page_teach_the_feed(client, world, ayesha):
    def stitch_one():
        forget_impressions()
        order = [b for s in feed(client, ayesha, seed=2)["sections"]
                 if s["key"] in ("for_you", "more_for_you") for b in s["businesses"]]
        return next((i, b["reason"]) for i, b in enumerate(order) if b["name"] == "Stitch One")

    before, _ = stitch_one()
    for _ in range(3):
        post_events(client, ayesha,
                    {"kind": "call", "business_id": world["Stitch One"]},
                    {"kind": "dwell", "business_id": world["Stitch One"], "value": 40})
    after, why = stitch_one()
    assert after < before
    assert why == "Because you like tailors"


def test_feed_logs_impressions_for_signed_in_users(client, world, ayesha):
    body = feed(client, ayesha)
    db = TestingSessionLocal()
    logged = db.scalars(select(UserEvent).where(UserEvent.kind == EventKind.impression)).all()
    db.close()
    shown = sum(len(s["businesses"]) for s in body["sections"])
    assert len(logged) == shown
    assert {e.feed_id for e in logged} == {body["feed_id"]}
    assert {e.surface for e in logged} == {s["key"] for s in body["sections"]}


def test_switch_off_stops_learning_but_keeps_hidden_places(client, world, ayesha):
    client.post(f"{P}/activity/hide", headers=ayesha, json={"business_id": world["Paws"]})
    r = client.patch(f"{P}/users/me", headers=ayesha, json={"personalized_feed": False})
    assert r.status_code == 200 and r.json()["personalized_feed"] is False
    body = feed(client, ayesha)
    assert body["personalized"] is False
    assert world["Paws"] not in all_ids(body)
    assert post_events(client, ayesha, {"kind": "tap", "business_id": world["Bake One"]}
                       ).json() == {"stored": 0}
    db = TestingSessionLocal()
    assert db.scalar(select(UserEvent.id).where(UserEvent.kind == EventKind.impression)) is None
    db.close()


def test_clear_activity_keeps_choices_and_detaches_views(client, world, ayesha):
    client.get(f"{P}/businesses/{world['Paws']}", headers=ayesha)  # a profile view
    post_events(client, ayesha, {"kind": "share", "business_id": world["Paws"]})
    client.post(f"{P}/activity/hide", headers=ayesha, json={"business_id": world["Pages"]})
    feed(client, ayesha)
    assert client.delete(f"{P}/activity", headers=ayesha).status_code == 204
    db = TestingSessionLocal()
    kinds = {e.kind for e in db.scalars(select(UserEvent))}
    view = db.scalar(select(BusinessView))
    db.close()
    assert kinds == {EventKind.hide}
    assert view is not None and view.viewer_id is None  # the owner's count stays


def test_purge_deletes_activity_older_than_90_days(world):
    db = TestingSessionLocal()
    user = User(email="old@khojlo.app", full_name="Old")
    db.add(user)
    db.flush()
    db.add_all([
        UserEvent(user_id=user.id, business_id=world["Paws"], kind=EventKind.tap,
                  created_at=NOW - timedelta(days=91)),
        UserEvent(user_id=user.id, business_id=world["Paws"], kind=EventKind.tap,
                  created_at=NOW - timedelta(days=89)),
    ])
    db.commit()
    assert events.purge_old(db, NOW) == 1
    assert len(db.scalars(select(UserEvent)).all()) == 1
    db.close()


def test_deleting_the_account_deletes_its_activity(client, world, ayesha):
    post_events(client, ayesha, {"kind": "tap", "business_id": world["Paws"]})
    client.post(f"{P}/activity/hide", headers=ayesha, json={"business_id": world["Pages"]})
    r = client.request("DELETE", f"{P}/users/me", headers=ayesha,
                       json={"password": "password123"})
    assert r.status_code == 204
    db = TestingSessionLocal()
    assert db.scalar(select(UserEvent.id)) is None
    db.close()
