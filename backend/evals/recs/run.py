"""Offline evaluation of the personalised feed (Module 10). No keys, no network.

    python -m evals.recs.run                 # 20 runs of 1,000 simulated users (about 2 min)
    python -m evals.recs.run --runs 1 --seed 7

What it does, on the seed catalogue in a throwaway in-memory SQLite (never the shared DB):

1. Simulates users. Each has a hidden taste (2 favourite categories, a home area, a price
   level). For 4 weeks they browse a mix of random and popular places, which our ranker
   never chose, and view, save, message and review them with probabilities that follow
   their hidden taste.
2. Holds out each user's last 20% of saves (and everything they did from then on).
3. Ranks the places they haven't saved yet with four rankers: random; top rated (what
   "Trending today" did before Module 10); interests only (the old "Because you like" row);
   and the Module 10 scorer with variety and exploration slots.
4. Reports precision@6, recall@10 and nDCG@10 against the held-out saves, plus how many
   categories the top 6 shows, catalogue coverage, and the share of new and of small
   businesses in the top 10. Then an ablation: the scorer with one signal turned off.
5. Does it all again with other random users (seeds 1 to 20) and reports the average. One
   run is about 430 users with one held-out save each, so a single nDCG can be 0.02 off
   either way: never quote one run.

Honest limit: the simulated users follow rules we wrote. This shows the ranking behaves as
designed (it finds what a user's history points to, and keeps room for new places); it is
not proof that real people will like it. Writes `evals/recs/last_run.json`.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from collections import defaultdict
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.db import seed as seed_module
from app.models.business import BusinessProfile
from app.services.business_service import haversine_km, is_new_business
from app.services.recs import scorer
from app.services.recs.covisit import STRENGTH, similarity
from app.services.recs.feed import listed_businesses
from app.services.recs.profile import Action, build_profile
from app.services.recs.rerank import diversify, with_exploration
from app.services.recs.scorer import Context, percentiles, score_all
from app.services.review_service import ranking_score

NOW = datetime(2026, 9, 23, 7, 0, tzinfo=timezone.utc)  # the same frozen clock as Kai's eval
DAYS = 28
HOLD_OUT = 0.2
K_SHORT, K_LONG = 6, 10
OUT = Path(__file__).with_name("last_run.json")

# Pass bars from the module record. nDCG isn't one the scorer beats the old row on: the
# places kept for variety and for new businesses (BR-24) push some favourites down a little.
# `ndcg_cost` is how much of that we accept, so a later change can't make it much worse.
BARS = {"new_share@10": 0.30, "categories@6_with_2_interests": 3.0, "ndcg_cost": 0.05}
OLD, NEW = "interests only (old row)", "Module 10 scorer"


# ───────────────────────── the world ─────────────────────────

def catalogue() -> list[BusinessProfile]:
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    seed_module.INCLUDE_PHOTOS = False
    seed_module.seed(db, now=NOW)
    businesses = listed_businesses(db)  # eager-loaded, usable after the session closes
    db.close()
    return businesses


@dataclass
class SimUser:
    id: int
    favourites: list[str]
    home: tuple[float, float]
    price: str
    interests: list[str]
    actions: list[Action] = field(default_factory=list)
    held_out: set[int] = field(default_factory=set)


def taste(u: SimUser, b: BusinessProfile) -> float:
    """The user's hidden liking for a place, 0..1 (the ground truth the rankers can't see)."""
    cat = b.category.slug if b.category else ""
    liking = 0.55 if cat in u.favourites else 0.05
    liking += 0.15 if b.price_level == u.price else 0.0
    if b.latitude is not None:
        km = haversine_km(u.home[0], u.home[1], b.latitude, b.longitude)
        liking += 0.15 / (1 + km / 3)
    liking += 0.10 * max(0.0, ranking_score(b.rating, b.review_count)) / 5
    return min(1.0, liking)


def simulate(businesses: list[BusinessProfile], n: int, rng: random.Random) -> list[SimUser]:
    cats = sorted({b.category.slug for b in businesses if b.category})
    by_cat = defaultdict(list)
    for b in businesses:
        if b.category:
            by_cat[b.category.slug].append(b)
    homes = [(b.latitude, b.longitude) for b in businesses if b.latitude is not None]
    popularity = [max(1, b.save_count or 0) for b in businesses]
    users = []
    for uid in range(1, n + 1):
        favourites = rng.sample(cats, 2)
        interests = [c for c in favourites if rng.random() < 0.7]
        if rng.random() < 0.2:
            interests.append(rng.choice(cats))  # people tick things they don't mean
        u = SimUser(uid, favourites, rng.choice(homes), rng.choice(["$", "$$", "$$$"]),
                    sorted(set(interests)))
        # 4 weeks of browsing a mix the ranker didn't choose: random, popular, a category.
        for _ in range(rng.randint(15, 40)):
            mode = rng.random()
            if mode < 0.4:
                b = rng.choice(businesses)
            elif mode < 0.7:
                b = rng.choices(businesses, weights=popularity)[0]
            else:
                b = rng.choice(by_cat[rng.choice(favourites)] or businesses)
            like = taste(u, b)
            at = NOW - timedelta(days=DAYS * rng.random())
            if rng.random() < 0.3 + 0.6 * like:
                u.actions.append(Action("view", at, b.id))
                if rng.random() < like ** 2:
                    u.actions.append(Action("save", at + timedelta(minutes=1), b.id))
                    if rng.random() < 0.3:
                        u.actions.append(Action("review_good", at + timedelta(days=1), b.id))
                elif rng.random() < 0.1 * like:
                    u.actions.append(Action("chat", at + timedelta(minutes=2), b.id))
        users.append(u)
    return users


def split(u: SimUser) -> bool:
    """Hold out the last 20% of saves and everything from then on. False: too few saves."""
    saves = sorted((a for a in u.actions if a.kind == "save"), key=lambda a: a.at)
    saves = [a for i, a in enumerate(saves) if a.business_id not in
             {s.business_id for s in saves[:i]}]
    if len(saves) < 3:
        return False
    keep = len(saves) - max(1, round(len(saves) * HOLD_OUT))
    cut = saves[keep].at
    train = [a for a in u.actions if a.at < cut]
    trained = {a.business_id for a in train if a.kind in ("save", "review_good", "chat")}
    u.held_out = {a.business_id for a in saves[keep:]} - trained
    u.actions = train
    return bool(u.held_out)


# ───────────────────────── rankers ─────────────────────────

Ranker = Callable[[SimUser, list[BusinessProfile], dict, random.Random], list[int]]


def candidates(u: SimUser, businesses: list[BusinessProfile]) -> list[BusinessProfile]:
    yours = {a.business_id for a in u.actions if a.kind in ("save", "review_good", "chat")}
    return [b for b in businesses if b.id not in yours]


def rank_random(u, businesses, shared, rng):
    ids = [b.id for b in candidates(u, businesses)]
    rng.shuffle(ids)
    return ids


def rank_top_rated(u, businesses, shared, rng):
    return [b.id for b in sorted(candidates(u, businesses),
                                 key=lambda b: (-ranking_score(b.rating, b.review_count), b.id))]


def rank_interests_only(u, businesses, shared, rng):
    pool = sorted(candidates(u, businesses), key=lambda b: (-(b.save_count or 0), b.id))
    liked = [b.id for b in pool if b.category and b.category.slug in u.interests]
    return liked + [b.id for b in pool if b.id not in set(liked)]


def rank_scorer(u, businesses, shared, rng, *, rerank=True):
    cat = {b.id: b for b in businesses}
    profile = build_profile(u.actions, cat, NOW, user_id=u.id, interests=u.interests)
    ctx = Context(now=NOW, origin=u.home, trending=shared["trending"], small=shared["small"],
                  similar=shared["similar"])
    scored = sorted((s for s in score_all(candidates(u, businesses), profile, ctx)),
                    key=lambda s: (-s.score, s.id))
    if not rerank:
        return [s.id for s in scored]
    return [s.id for s in with_exploration(diversify(scored), profile, rng)]


def rank_score_only(u, businesses, shared, rng):
    """What variety and the slots for new places cost: the same score without them."""
    return rank_scorer(u, businesses, shared, rng, rerank=False)


RANKERS: dict[str, Ranker] = {
    "random": rank_random,
    "top rated (old Trending)": rank_top_rated,
    OLD: rank_interests_only,
    "Module 10, score only": rank_score_only,
    NEW: rank_scorer,
}


# ───────────────────────── metrics ─────────────────────────

def ndcg(ranked: list[int], relevant: set[int], k: int) -> float:
    gain = sum(1 / math.log2(i + 2) for i, b in enumerate(ranked[:k]) if b in relevant)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant))))
    return gain / ideal if ideal else 0.0


def evaluate(ranker: Ranker, users: list[SimUser], businesses: list[BusinessProfile],
             shared: dict, seed: int) -> dict[str, float]:
    by_id = {b.id: b for b in businesses}
    small = {i for i, v in shared["small"].items() if v >= 0.5}
    rows = defaultdict(list)
    shown: set[int] = set()
    for u in users:
        ranked = ranker(u, businesses, shared, random.Random(seed * 1_000 + u.id))
        top6, top10 = ranked[:K_SHORT], ranked[:K_LONG]
        hits6 = len(set(top6) & u.held_out)
        rows["precision@6"].append(hits6 / K_SHORT)
        rows["recall@10"].append(len(set(top10) & u.held_out) / len(u.held_out))
        rows["ndcg@10"].append(ndcg(ranked, u.held_out, K_LONG))
        cats6 = {by_id[b].category.slug for b in top6 if by_id[b].category}
        rows["categories@6"].append(len(cats6))
        if len(u.interests) >= 2:
            rows["categories@6_with_2_interests"].append(len(cats6))
        rows["new_share@10"].append(
            sum(is_new_business(by_id[b], NOW) for b in top10) / len(top10))
        rows["small_share@10"].append(sum(b in small for b in top10) / len(top10))
        shown.update(top10)
    out = {k: statistics.fmean(v) for k, v in rows.items()}
    out["coverage@10"] = len(shown) / len(businesses)
    return out


def shared_signals(users: list[SimUser], businesses: list[BusinessProfile]) -> dict:
    """What the server would know from everyone: co-visitation, trending, small."""
    interactions = defaultdict(lambda: defaultdict(float))
    recent = defaultdict(float)
    for u in users:
        for a in u.actions:
            if a.business_id is not None and a.kind in STRENGTH:
                interactions[u.id][a.business_id] += STRENGTH[a.kind]
            if a.business_id is not None and a.at >= NOW - timedelta(days=7):
                recent[a.business_id] += 3 if a.kind == "save" else 1
    ids = [b.id for b in businesses]
    all_time = {b.id: float((b.view_count or 0) + 3 * (b.save_count or 0)) for b in businesses}
    known = percentiles(all_time, ids)
    return {"similar": similarity(interactions), "trending": percentiles(recent, ids),
            "small": {i: 1 - known[i] for i in ids}}


@contextmanager
def without(signal: str):
    saved = scorer.WEIGHTS[signal]
    scorer.WEIGHTS[signal] = 0.0
    try:
        yield
    finally:
        scorer.WEIGHTS[signal] = saved


# ───────────────────────── report ─────────────────────────

COLUMNS = ["precision@6", "recall@10", "ndcg@10", "categories@6", "coverage@10",
           "new_share@10", "small_share@10"]


def table(results: dict[str, dict[str, float]]) -> str:
    head = "| Ranker | " + " | ".join(COLUMNS) + " |"
    lines = [head, "|" + "---|" * (len(COLUMNS) + 1)]
    for name, r in results.items():
        cells = [f"{r[c]:.2f}" if c.startswith("categories") else f"{r[c]:.1%}" if "share" in c
                 or c.startswith("coverage") else f"{r[c]:.3f}" for c in COLUMNS]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


Results = dict[str, dict[str, float]]  # ranker → metric → value


def average(runs: list[Results]) -> Results:
    return {name: {m: statistics.fmean(run[name][m] for run in runs) for m in values}
            for name, values in runs[0].items()}


def compare(runs: list[Results], metric: str) -> dict[str, float]:
    """The scorer against the old row on the same users: the average difference, how far off
    that average could be (95%), and in how many runs the scorer won."""
    diffs = [run[NEW][metric] - run[OLD][metric] for run in runs]
    margin = 1.96 * statistics.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
    return {"difference": statistics.fmean(diffs), "margin": margin,
            "wins": sum(d > 0 for d in diffs), "runs": len(diffs)}


def check(runs: list[Results]) -> dict[str, bool]:
    new = average(runs)[NEW]
    recall, ndcg_ = compare(runs, "recall@10"), compare(runs, "ndcg@10")
    return {
        "finds more of what they saved next than interests-only (recall@10), beyond chance":
            recall["difference"] - recall["margin"] > 0,
        f"nDCG@10 at most {BARS['ndcg_cost']} below interests-only":
            ndcg_["difference"] >= -BARS["ndcg_cost"],
        "new businesses ≥ 30% of the top 10": new["new_share@10"] >= BARS["new_share@10"],
        "≥ 3 categories in the top 6 (users with 2+ interests)":
            new["categories@6_with_2_interests"] >= BARS["categories@6_with_2_interests"],
    }


def one_run(businesses: list[BusinessProfile], n: int, seed: int
            ) -> tuple[int, Results, Results]:
    """(users with held-out saves, every ranker, the ablation)."""
    users = [u for u in simulate(businesses, n, random.Random(seed)) if split(u)]
    shared = shared_signals(users, businesses)
    results = {name: evaluate(r, users, businesses, shared, seed)
               for name, r in RANKERS.items()}
    ablation = {}
    for signal in scorer.WEIGHTS:
        with without(signal):
            ablation[f"without {signal}"] = evaluate(rank_scorer, users, businesses, shared,
                                                     seed)
    return len(users), results, ablation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--users", type=int, default=1000)
    parser.add_argument("--runs", type=int, default=20, help="how many sets of random users")
    parser.add_argument("--seed", type=int, default=1, help="the first run's seed")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")

    businesses = catalogue()
    seeds = range(args.seed, args.seed + args.runs)
    counts, runs, ablations = zip(*(one_run(businesses, args.users, s) for s in seeds))
    runs, ablations = list(runs), list(ablations)
    print(f"{len(businesses)} businesses ({sum(is_new_business(b, NOW) for b in businesses)} "
          f"new). Average of {args.runs} run(s), each with {min(counts)} to {max(counts)} "
          "simulated users with held-out saves.\n")

    results, ablation = average(runs), average(ablations)
    print(table(results))
    print("\nAblation (Module 10 scorer with one signal turned off):\n")
    print(table({"all signals": results[NEW], **ablation}))

    print("\nModule 10 scorer against interests only, on the same users:")
    compared = {m: compare(runs, m) for m in ("precision@6", "recall@10", "ndcg@10")}
    for m, c in compared.items():
        print(f"  {m:12} {c['difference']:+.3f} ± {c['margin']:.3f}, better in "
              f"{c['wins']} of {c['runs']} runs")

    checks = check(runs)
    print()
    for label, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {label}")
    if args.runs < 10:
        print("\nToo few runs to quote: use --runs 20.")
    OUT.write_text(json.dumps({
        "runs": args.runs, "first_seed": args.seed, "users": list(counts), "results": results,
        "ablation": ablation, "compared": compared, "checks": checks,
    }, indent=2, ensure_ascii=False) + "\n")
    print(f"\nWrote {OUT.relative_to(Path.cwd()) if OUT.is_relative_to(Path.cwd()) else OUT}")


if __name__ == "__main__":
    main()
