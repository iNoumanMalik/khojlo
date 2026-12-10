"""Offline red-team evaluation of the moderation rules (Module 8). No keys, no network.

    python -m evals.moderation.run          # a few seconds
    python -m evals.moderation.run -v       # and list every miss and false alarm

It runs 60 deceptive and 60 honest texts (cases.py) through the rules as they were at the
60% evaluation (rules_60.py, frozen) and as they are now, and the seed's reviews, replies
and listings as a second honest set. Three checks must pass: at least 85% of the deceptive
texts caught, at most 5% of the honest ones flagged, and none of the seed's.

Two honest limits. We wrote the cases, so the rules are tuned to them: the number to quote
is the one on `FRESH` (wordings the rules were never tuned to), and better still on a
teammate's `BLIND` set. And the 60% rules never looked at owner replies
or brand names, so some of the gain is coverage, not cleverness. Writes `last_run.json`,
which the admin panel's Trust card reads.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.db import seed as seed_module
from app.models.business import BusinessProfile
from app.models.review import Review
from app.services import brands, moderation_rules
from evals.moderation import rules_60
from evals.moderation.cases import BAD, BLIND, FRESH, GOOD, OWN_PHONE, SECOND, Case

OUT = Path(__file__).with_name("last_run.json")
BARS = {"caught": 0.85, "false_alarms": 0.05, "seed_flags": 0}
OWN = {"".join(c for c in OWN_PHONE if c.isdigit())[-10:]}


def then(c: Case) -> list[str]:
    """What the 60% rules flagged. They didn't read owner replies or check names."""
    if c.place in ("reply", "name"):
        return []
    return [h.rule for h in rules_60.scan_text(c.text, review=c.place == "review")]


def now(c: Case) -> list[str]:
    if c.place == "name":
        hits = [h.rule for h in moderation_rules.scan_text(c.text)]
        return hits + (["brand_lookalike"] if brands.match(c.text) else [])
    return [h.rule for h in moderation_rules.scan_text(
        c.text, review=c.place == "review", reply=c.place == "reply", own_numbers=OWN)]


def seed_flags() -> list[tuple[str, list[str]]]:
    """Flags on the demo data, apart from the spam review seeded on purpose."""
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    seed_module.INCLUDE_PHOTOS = False
    seed_module.seed(db)
    planted = {u.id for u in db.scalars(select(seed_module.User).where(
        seed_module.User.email.in_(seed_module.PLANTED_EMAILS)))}
    found = []
    for r in db.scalars(select(Review)):
        own = moderation_rules.own_numbers(r.business)
        if r.user_id not in planted:
            found.append((r.comment, [h.rule for h in moderation_rules.scan_text(
                r.comment, review=True, own_numbers=own)]))
            if r.owner_reply:
                found.append((r.owner_reply, [h.rule for h in moderation_rules.scan_text(
                    r.owner_reply, reply=True, own_numbers=own)]))
    for b in db.scalars(select(BusinessProfile)):
        if b.owner_id in planted:
            continue
        rules = [h.rule for h in moderation_rules.scan_text(moderation_rules.business_text(b))]
        found.append((b.name, rules + (["brand_lookalike"] if brands.match(b.name) else [])))
    db.close()
    return found


def rate(cases: list[Case], flag: Callable[[Case], list[str]]) -> float:
    return sum(bool(flag(c)) for c in cases) / len(cases) if cases else 0.0


def evaluate() -> dict:
    threats: dict[str, list[Case]] = defaultdict(list)
    for c in BAD:
        threats[c.threat].append(c)
    seed = seed_flags()
    result = {
        "ran_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "bad": len(BAD), "good": len(GOOD), "seed": len(seed),
        "then": {"caught": rate(BAD, then), "false_alarms": rate(GOOD, then)},
        "now": {"caught": rate(BAD, now), "false_alarms": rate(GOOD, now)},
        "threats": [{"threat": t, "cases": len(cs), "then": sum(bool(then(c)) for c in cs),
                     "now": sum(bool(now(c)) for c in cs)} for t, cs in threats.items()],
        "missed": [c.id for c in BAD if not now(c)],
        "wrongly_flagged": {c.id: now(c) for c in GOOD if now(c)},
        "seed_flags": {text: rules for text, rules in seed if rules},
    }
    for name, cases in (("second", SECOND), ("fresh", FRESH), ("blind", BLIND)):
        if cases:
            bad, good = ([c for b, c in cases if b], [c for b, c in cases if not b])
            result[name] = {
                "bad": len(bad), "good": len(good), "caught": rate(bad, now),
                "false_alarms": rate(good, now), "then_caught": rate(bad, then),
                "missed": [c.id for c in bad if not now(c)],
                "wrongly_flagged": [c.id for c in good if now(c)],
            }
    result["checks"] = {
        "caught": result["now"]["caught"] >= BARS["caught"],
        "false_alarms": result["now"]["false_alarms"] <= BARS["false_alarms"],
        "seed_flags": len(result["seed_flags"]) <= BARS["seed_flags"],
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--no-save", action="store_true", help="don't write last_run.json")
    args = parser.parse_args()
    r = evaluate()
    print(f"{'Threat':<24}{'cases':>6}{'at 60%':>8}{'now':>6}")
    for t in r["threats"]:
        print(f"{t['threat']:<24}{t['cases']:>6}{t['then']:>8}{t['now']:>6}")
    for label, key in (("Deceptive texts caught", "caught"), ("Honest texts flagged",
                                                               "false_alarms")):
        print(f"{label:<24}{r['then'][key]:>13.0%} →{r['now'][key]:>5.0%}")
    for name, label in (("second", "Second set"), ("fresh", "Fresh wordings, not tuned to"),
                        ("blind", "Teammate's set")):
        if name in r:
            x = r[name]
            print(f"{label}: caught {x['caught']:.0%} of {x['bad']} "
                  f"(at 60%: {x['then_caught']:.0%}), flagged {x['false_alarms']:.0%} of "
                  f"{x['good']} honest. Missed {x['missed']}, wrong {x['wrongly_flagged']}")
    print(f"Seed texts flagged: {len(r['seed_flags'])} of {r['seed']}")
    if args.verbose:
        by_id = {c.id: c for c in BAD + GOOD}
        for i in r["missed"]:
            print(f"  MISSED  {i}: {by_id[i].text}")
        for i, rules in r["wrongly_flagged"].items():
            print(f"  WRONG   {i} {rules}: {by_id[i].text}")
        for text, rules in r["seed_flags"].items():
            print(f"  SEED    {rules}: {text}")
    for name, ok in r["checks"].items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    if not args.no_save:
        OUT.write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if all(r["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
