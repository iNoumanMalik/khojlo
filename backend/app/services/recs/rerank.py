"""Re-ranking: variety, and room for new and small businesses (Module 10, BR-24).

The score alone would fill a row with the one category the user loves. Greedy fill instead:
each pick loses 0.15 for every place of the same category among the last few picks, and no
category may take more than 2 of any 6 places in a row. Then every 4th place is an
exploration slot: a new or less-known business outside the user's top categories.
"""
from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import replace

from app.services.recs.profile import TasteProfile
from app.services.recs.scorer import Scored

WINDOW = 6
CATEGORY_CAP = 2
SAME_CATEGORY_PENALTY = 0.15
EXPLORE_EVERY = 4  # 1 in 4 slots (decided 8 Dec 2026)
EXPLORE_CHOICES = 5


def diversify(ranked: Sequence[Scored], size: int | None = None) -> list[Scored]:
    """Greedy pick by score with a same-category penalty and a hard cap per window."""
    remaining = list(ranked)
    out: list[Scored] = []
    limit = len(remaining) if size is None else min(size, len(remaining))
    while len(out) < limit:
        recent = [s.category for s in out[-(WINDOW - 1):]]
        best: tuple[Scored, float] | None = None
        capped: tuple[Scored, float] | None = None
        for s in remaining:
            same = recent.count(s.category) if s.category else 0
            value = s.score - SAME_CATEGORY_PENALTY * same
            if same >= CATEGORY_CAP:
                if capped is None or value > capped[1]:
                    capped = (s, value)
            elif best is None or value > best[1]:
                best = (s, value)
        pick = (best or capped)[0]  # a capped one only when nothing else is left
        out.append(pick)
        remaining.remove(pick)
    return out


def is_explorable(s: Scored, profile: TasteProfile) -> bool:
    """New, or in the less-known half, and outside the user's two favourite categories.
    Only trusted places get the spotlight (BR-25)."""
    if not s.spotlight or not (s.features["fresh"] > 0 or s.features["small"] >= 0.5):
        return False
    return s.category not in set(profile.top_categories(2))


def with_exploration(ranked: Sequence[Scored], profile: TasteProfile, rng: random.Random,
                     *, every: int = EXPLORE_EVERY,
                     explorable: Callable[[Scored, TasteProfile], bool] = is_explorable,
                     ) -> list[Scored]:
    """Put an exploration pick at every `every`-th position (4th, 8th, ...). The pick is
    one of the best few explorable places, chosen with the refresh seed so it rotates.
    Exploration picks come back as copies marked `explore` (the input isn't changed)."""
    pool = sorted((s for s in ranked if explorable(s, profile)), key=lambda s: -s.score)
    rest = list(ranked)
    out: list[Scored] = []
    while rest:
        if (len(out) + 1) % every == 0 and pool:
            choices = pool[:EXPLORE_CHOICES]
            pick = rng.choices(choices, weights=[max(0.01, c.score) for c in choices])[0]
            pool = [s for s in pool if s.id != pick.id]
            rest = [s for s in rest if s.id != pick.id]
            out.append(replace(pick, explore=True))
            continue
        s = rest.pop(0)
        pool = [p for p in pool if p.id != s.id]
        out.append(s)
    return out
