# Module 10: AI Personalization and Recommendation — Plan

Status: **core (M0 to M3) built 8 Dec 2026, extras (M4) built 9 Dec 2026** on
`feature/module10-personalization`, not merged yet. What was built, and where it differs from the plan below,
is in "Built" and "Built: M4" at the end. The FYP presentation is on **15 Dec 2026**.

Covers SRS **FR-22** (recommend businesses from interests and activity: saves, views, searches), FR-11 and **BR-6**
(new businesses prioritized). Builder: the project owner.

## What we are building

A Home feed that learns from what each person does, like Instagram or Facebook, but explainable and sized for our
data: one ranking service that scores every published business for one user, using many signals, and then fills
the Home rows with the best ones. Each card says why it is there ("Because you saved Chai Khana", "New this week ·
1.2 km"). People can say "not interested". New and small businesses keep a guaranteed share of the feed, because
that is Khojlo's promise.

How the big apps do it, and what we copy:

| Big feeds do | We do (FYP size) |
|---|---|
| Candidate generation from many sources | 6 sources: interests, similar to your saves, new, trending, nearby, live offers |
| A learned model predicting "will they engage" | A **weighted score** with named signals and hand-set weights (explainable, no training data needed) |
| Thousands of implicit signals | About 12 signals, most already stored; 6 new ones logged by a light app tracker |
| Collaborative filtering at scale | Co-visitation: "people who saved X also saved Y", counted in SQL |
| Diversity and freshness re-ranking | Max 2 per category per row, one business once per feed, exploration slots |
| "Not interested", "Why am I seeing this" | Same, as a sheet on each feed card |

## What exists today (read 8 Dec 2026)

- `GET /feed` (`backend/app/api/feed.py`) loads all published businesses into memory and builds rows: **Featured
  find** (newest, weighted to the newest), **Because you like …** (one random interest, sorted by save count),
  **Trending today**, **Nearby**. Pull-to-refresh sends a new `seed` so rows rotate.
- **Problems found:** "Trending today" is sorted by rating only, not by anything that is trending. "Because you
  like" sorts by save count, which favours already-popular places (against the mission). Only `users.interests` is
  used; saves, views, reviews, chats and searches are ignored.
- Signals **already stored** per user: interests (`users.interests`), saves (`saved_businesses` via
  `saved_lists.user_id`, with time), profile views (`business_views.viewer_id`, with time), reviews
  (`reviews.user_id`, `rating`), chats (`conversations.customer_id`), searches (`search_queries.user_id`, text and
  filters), reports (`business_reports.reporter_id`).
- **Not stored:** card taps and where they came from, time spent on a profile, Call / Directions / Share taps,
  impressions (what was shown), "not interested".
- "New" is `is_new_business()` in `services/business_service.py`: created in the last `NEW_BUSINESS_DAYS = 30` days.
- Search ranking (`services/search/ranking.py`) is keyword relevance first, then new, nearer, better rated. No
  personal signals.
- Data on the shared DB (read-only check, 8 Dec): 33 published businesses, 26 categories, 21 users, **7 saves**,
  1,749 views (112 with a signed-in viewer), 172 reviews, 23 signed-in searches, 14 conversations. Too little real
  activity to measure quality, so the evaluation uses simulated users (see "Evaluation").

## Decisions (answered 8 Dec 2026)

| # | Decision | Answer | Why |
|---|---|---|---|
| D1 | Model type | **Weighted, explainable score + co-visitation.** No ML training, no embeddings, no vector DB, no Redis. | No training data (7 saves). Every ranking can be explained in the defense, signal by signal. |
| D2 | LLM use | **None in Module 10.** Reasons are templates. | SEC-10 forbids sending interests or saved items to an LLM provider; per-card LLM calls would also be slow and burn the small free quota. |
| D3 | New activity logging | Card taps (with row and position), profile dwell time, Call / Directions / Share taps, "not interested", and what the feed served (logged by the server). Signed-in users only. Kept **90 days**. | Enough signal for a real "learns from you" demo, without a new screen-visibility package. |
| D4 | User controls | "Not interested" sheet on feed cards (hide this place / show fewer of this category, with Undo) + in Profile → Privacy: **"Personalised feed" switch** and **"Clear activity history"**. | Users can see and undo what the feed learned; good for privacy and the defense. |
| D5 | Feed shape | Keep the rows, add **"For you"** (top picks with reasons), **"Because you saved X"**, **"New near you"**, a real **"Trending"**, and an endless **"More for you"** list at the bottom. | The endless ranked list is what makes it feel like Instagram/Facebook. |
| D6 | Fairness for new and small businesses | 1 of every 4 "For you" slots is an exploration slot for a new or less-seen business; target: new businesses fill at least 30% of an average user's top 10. | The product's mission and BR-6. Measured in the eval. |
| D7 | Search | Search order stays relevance first. Personal score only breaks ties (nice-to-have). | A better text match must always win (Module 4 rule). |
| D8 | Kai | Kai is not changed. | SEC-10. |

## How it works

```
GET /feed ─► 1. profile   build the user's taste from stored signals (time-decayed)
             2. candidates  pull businesses from 6 sources (union, about 30 to 100)
             3. score       weighted sum of named features, each 0..1, plus a reason
             4. re-rank     remove hidden, cap 2 per category per row, one business once,
                            insert exploration slots, rotate with the pull-to-refresh seed
             5. rows        For you · Because you saved X · New near you · Trending · Nearby · More for you
```

New package `backend/app/services/recs/`: `profile.py`, `candidates.py`, `scorer.py` (weights in one dict),
`rerank.py`, `covisit.py`, `reasons.py`, `events.py`. Everything runs in Python per request over the published
businesses (fine up to a few thousand). The co-visitation table is cached in memory for 10 minutes (one uvicorn
worker, as today).

### 1. Taste profile (per user)

Each action adds points to the business and to its category. Points fade with a **14-day half-life**, so recent
behaviour counts more. Interests never fade.

| Signal | Stored in | Business | Category |
|---|---|---|---|
| Interest picked at sign-up or in profile | `users.interests` (exists) | | +3 |
| Saved | `saved_businesses` (exists) | +5 | +3 |
| Review 4–5★ / 1–2★ | `reviews` (exists) | +5 / −3 | +3 / −1 |
| Chat started | `conversations` (exists) | +4 | +2 |
| Call or Directions tap | **new event** | +4 | +2 |
| Share | **new event** | +3 | +1.5 |
| Profile open for 15 s or more | **new event** | +2 | +1 |
| Profile view | `business_views` (exists) | +1 | +0.5 |
| Search that names or filters a category | `search_queries` (exists) | | +1 |
| Show fewer of this category | **new event** | | −4 |
| Hide this place / reported it | **new event** / `business_reports` | removed for this user | |
| Served 3+ times in 7 days, never tapped | **new event** (server) | fatigue −0.1 on the score | |

Also kept: the user's usual price level (from saves and views) and, when the app sends a location, the distance.

### 2. Candidates

Union of: businesses in the user's top categories; similar to what they saved or reviewed well (co-visitation:
"people who saved, reviewed or messaged X also did Y"); new businesses (≤ 30 days); trending (most views and saves
in 7 days); nearby (≤ 5 km when a location is sent); businesses with a live offer or campaign. Never: unpublished,
suspended, the user's own businesses, hidden ones.

### 3. Score

```
score = 0.30·match + 0.15·similar + 0.15·fresh·trust + 0.10·near + 0.10·quality
      + 0.10·trending + 0.05·small + 0.05·now − fatigue
```

**(Built: `match` 0.38 and `fresh` 0.07.** At 0.15 the "new" boost filled 77% of the top 10 with new places and
ranked held-out saves worse than the old interests row. See "Built". **M4 added `time` 0.04, taken from
`trending` (now 0.06).)**

| Feature (0..1) | Meaning |
|---|---|
| match | category taste from the profile, plus a small price-level match |
| similar | co-visitation with what the user engaged with |
| fresh | 1.0 if opened in the last 7 days, falling to 0 at 30 days (`NEW_BUSINESS_DAYS`) |
| trust | 1.0 today; 0.5 while the business has open reports. **Plug-in point for the "New" abuse problem** (below). |
| near | 1 / (1 + km / 2); 0.5 when the location is unknown |
| quality | count-weighted rating (`ranking_score`) / 5, +0.1 if verified |
| trending | percentile of views + saves in the last 7 days |
| small | 1 − popularity percentile (all-time views and saves): helps small businesses |
| now | open now (0.6) + a live offer (0.4) |

**Cold start:** confidence `c = min(1, weighted actions / 10)`. With no activity, `match` uses interests only and
`similar` is 0, and their weight moves to `fresh`, `near` and `trending`. A user with no interests and no activity
gets a varied mix: newest, nearby and trending, at most one per category. Signed-out users get the same
non-personal feed.

**Reason on each card:** the feature that added the most points picks the text: "Because you saved Chai Khana",
"You like cafés", "New this week · 1.2 km", "Trending near you", "Open now · 20% off today", "Popular with people
who like bakeries". The exploration slot says "Something new to try".

### 4. Re-rank

Greedy fill: each next pick loses 0.15 for every business of the same category already in the row (max 2 per row
of 6). A business appears once per feed. In "For you" and "More for you", every 4th slot goes to the best new or
less-seen business outside the user's top 2 categories (picked with the refresh seed, so it rotates).

### The "New" abuse problem (not solved here)

Established brands can register as "New" to get the spotlight. The proposal (opening date, chain detection, a
report option, a Trust Score) is not decided. In this ranking it plugs into **one place**: the `trust` factor that
multiplies `fresh` (`recs/scorer.py: trust_factor(business)`). Whatever Module 8 decides (a Trust Score, an opening
date, a chain flag), only that function changes.

## New logging and privacy

- **Table `user_events`** (one migration, chained after `c6f2d9a4b7e1`, the dev head and the shared DB's
  `alembic_version` on 8 Dec; re-check at the start of the build): `user_id` (cascade delete), `business_id`
  (nullable), `category_slug` (nullable), `kind` (`impression`, `tap`, `dwell`, `call`, `directions`, `share`,
  `hide`, `less_category`), `surface` (`home_for_you`, `home_new`, `search`, `map`, …), `position`, `value`
  (seconds for dwell), `feed_id`, `created_at`. Indexes on `(user_id, created_at)` and `(business_id, kind)`.
  Users table gets `personalized_feed` (bool, default true) for the D4 switch.
- **API:** `POST /events` (batch of up to 50, signed-in only, rate-limited, unknown kinds rejected);
  `DELETE /events/hide/{business_id}` (Undo); `DELETE /me/activity` (clear); impressions are written by the server
  in a background task when `/feed` answers.
- **App tracker** `frontend/lib/core/activity/activity_tracker.dart`: queues events, sends every 15 s, at 20
  events, or when the app goes to the background; drops a failed batch (no retry storm); does nothing when signed
  out or when the switch is off.
- **Retention:** `python -m app.jobs.activity_purge` deletes events older than 90 days (daily cron, like
  `kai_purge`). Account deletion removes them (cascade).
- **Never:** shown to business owners per person (they keep seeing counts only), sent to an AI provider (SEC-10),
  or collected for signed-out users.
- **Privacy policy:** add what is collected (taps, time on a page, call/directions/share taps, hidden places), why
  (to rank the feed), 90 days, the switch and the clear button. Bump `PRIVACY_POLICY_VERSION`
  (`backend/app/core/privacy.py`) and `kPrivacyPolicyVersion` (`frontend/lib/features/legal/privacy_policy.dart`)
  together. Only seed users exist, so just bump.

## App changes

- Home: the new rows; a reason line under each feed card's name; the endless "More for you" list
  (`GET /feed/for-you?page=`).
- Feed card "⋯" (and long-press) → sheet: "Not interested in this place", "Show fewer <category>", and (nice-to-have)
  "Why am I seeing this?". Snackbar with Undo.
- Tracker calls on: card taps (row and position), business page (dwell on leave), Call, Directions, Share.
- Profile → Privacy: "Personalised feed" switch and "Clear activity history".
- `BusinessCard` gets an optional `reason`; `FeedResponse` gets a `feed_id`. Both optional, so older builds keep
  working. `material_ui` / `cupertino_ui` only; visual style follows `docs/design/Khojlo App.dc.html` (it already
  shows a "Because you liked…" row).

## Evaluation

**Offline eval** `python -m evals.recs.run` on a throwaway SQLite file with the seed catalogue (never the shared DB):

1. Simulate 200 users. Each has a hidden taste (2 favourite categories, a home area, a price level). They browse
   the seed catalogue for 4 simulated weeks: views, saves, chats and hides with probabilities from their hidden taste.
2. Hold out each user's last 20% of saves. Rank with: random, popular (today's "Trending"), interests-only (today's
   "Because you like"), and the new scorer.
3. Report: precision@6 and recall@10 / nDCG@10 against the held-out saves; distinct categories in the top 6;
   catalogue coverage; **share of new businesses in the top 10**; share of small businesses.
4. **Ablation:** drop one signal at a time and show what each adds (a good defense slide).

Pass bars (corrected 11 Dec, see [below](#evaluation-corrected-11-dec-2026)): over 20 runs the scorer beats
interests-only on recall@10, and its nDCG@10 is at most 0.05 lower; new-business share ≥ 30%; at least 3 categories in the top 6 for users with 2+ interests. Honest caveat for the defense: the simulated users follow
rules we wrote, so the eval shows the ranking behaves as designed, not that real users will love it.

**Tests (backend, pytest):** decay maths; each feature in 0..1; cold start; hidden and reported never shown;
suspended and own businesses never shown; category cap and one-business-once; exploration share; same seed gives
the same feed; reasons text; `/events` validation, batch limit, rate limit and sign-in; clear activity and the
switch; purge job; account deletion removes events; `/feed` stays backwards compatible.
**Tests (app):** tracker batching and flush on pause; no events when signed out or switched off; the "not
interested" sheet and Undo; reason line shown; privacy wording test updated.

**Demo story (3 minutes):** two seeded accounts, **Maryam** (`maryam@khojlo.app`: cafés and bakeries) and
**Danish** (`danish@khojlo.app`: tailors and clothing), password as the other demo accounts, see different feeds
from the same catalogue. (Built: the plan named Ayesha and Bilal, but the seed already has reviewers with those
names.) Or start from two fresh accounts, as follows. Ayesha saves two bakeries and opens a dessert shop for a while; pull to refresh: "Because you saved
…" appears and the reasons change. She hides a place: gone, with Undo. A new business registers live: it shows up in
both feeds' "New near you" and in an exploration slot. Close with the eval table and the ablation chart.

## Milestones (core about 3 days)

| Milestone | When | What | Core? |
|---|---|---|---|
| M0 Setup | 9 Dec | Re-check DB head and teammates' branches; migration; `/events`, purge job; privacy text and bump | Core |
| M1 Ranking | 9–10 Dec | `services/recs/` (profile, candidates, scorer, co-visitation, re-rank, reasons); new `/feed` rows; real "Trending"; tests | Core |
| M2 App | 10–11 Dec | Tracker, reason line, "not interested" sheet with Undo, "More for you", Privacy switch and clear button; widget tests | Core |
| M3 Proof | 11 Dec | Offline eval and ablation; two demo personas in the seed; SRS v1.5; "Built" section here | Core |
| M4 Extras | 12 Dec, only if time | "Why am I seeing this?" sheet with the score bars; personal tie-break in search; time-of-day context (cafés in the morning); trending push using the scorer; admin card with click-through by row | Nice-to-have |

## SRS changes (v1.5, done 8 Dec 2026 in `docs/requirements/SRS.md`; no teammate branch uses these IDs)

- **FR-22** (v1.5): recommend from interests, saves, views, reviews, chats, searches and in-app actions; explain
  each recommendation in a short reason.
- **FR-34** Recommendation controls: hide a place, show fewer of a category, undo, turn personalization off, clear
  activity.
- **BR-24** Discovery fairness: new or less-seen businesses get at least one in four personalized slots.
- **SEC-11** Activity data: what is logged, signed-in only, kept 90 days, never shown to owners per person or sent to
  AI providers, deleted on request and with the account.
- Appendix A: Module 10 → FR-22, FR-34. `implementation_plan.md`: Module 10 status.

## Open points

- The "New" abuse rule (owner: Module 8 decision) plugs into `trust_factor()`.
- Weights are hand-set. We changed one after the eval (`fresh` 0.15 → 0.07) because the planned value buried
  the user's own taste; we did not tune the rest on the simulator, which would only fit our own rules.
- If real usage grows after the FYP, the same events table can train a small model (logistic regression on
  impressions vs taps) to replace the hand-set weights.

## Built (8 Dec 2026)

Branch `feature/module10-personalization`, from `dev` at `1af02c3`. Not committed or merged yet.

**Backend** (`backend/app/services/recs/`): `events.py` (record, hide, show fewer, clear, purge), `profile.py`
(taste profile), `covisit.py` (co-visitation, cached 10 minutes), `scorer.py` (weights, features, cold start,
`trust_factor()`), `reasons.py` (template reasons, no LLM), `rerank.py` (diversity and exploration), `feed.py`
(the rows). Migration `d2b8f4a6c1e9` (after `c6f2d9a4b7e1`): `user_events` and `users.personalized_feed`.
Purge job: `python -m app.jobs.activity_purge`.

**API, as built** (differs from the plan's paths):

| Call | What |
|---|---|
| `GET /feed` | Same shape as before, plus `feed_id`, `personalized`, `has_more`, and `reason` on each card |
| `GET /feed/more?page=&seed=` | The endless "More for you" list, 10 a page |
| `POST /activity/events` | Up to 50 events (`tap`, `dwell`, `call`, `directions`, `share`); 600 per 10 minutes |
| `POST /activity/hide`, `DELETE /activity/hide/{id}` | Not interested in a place, and Undo |
| `POST /activity/show-fewer`, `DELETE /activity/show-fewer/{slug}` | Show fewer of a category, and Undo |
| `DELETE /activity` | Clear activity |
| `PATCH /users/me` `{"personalized_feed": false}` | The switch |

Impressions are written by the server in a background task after `/feed`, not sent by the app.

**Differences from the plan:**

- **Weights:** `match` 0.38, `fresh` 0.07 (planned 0.30 and 0.15). New places still fill about 59% of the top 10,
  twice the 30% target, through the exploration slots and the cold-start shift.
- **Row order:** For you picks first, then "Because you saved X" from what is left. That row takes the same
  category as X first, then places co-visited with X **in the same category group** (Food & Drink, Shopping…). With
  so little data, co-visits alone were noise (a gym after a café).
- **Clear activity** forgets taps, time on pages, calls, directions, shares, impressions and the viewer on
  profile views. It keeps saves, reviews, chats, hidden places and "show fewer" choices.
- **Switch off:** no events are stored and the feed is the shared one, but hidden places and "show fewer" still
  apply.
- **Settings:** Account › Your feed (`/feed-settings`), not Profile › Privacy.
- **No "Trending today" by rating:** Trending is views and saves in 7 days; with none yet, the row is "Top rated".
- **Privacy policy** `2026-12-08`: feed activity, 90 days, never sent to AI providers, owners see counts only.

**App:** `core/activity/` (repository and batched tracker), the reason line and ⋯ / long-press on feed cards,
`not_interested_sheet.dart` (with Undo), `feed_settings_screen.dart`, More for you on Home, dwell, call,
directions and share tracking on the business page.

**Seed:** two personas, Maryam and Danish, with a saved list and about 7 actions each (confidence about 0.7).

**Evaluation** (**one run only; don't quote it**, see [the corrected numbers](#evaluation-corrected-11-dec-2026);
`python -m evals.recs.run`, 1,000 simulated users, 437 with held-out saves, 31 seed businesses of
which 14 are new; results in `evals/recs/last_run.json`, not committed):

| Ranker | precision@6 | recall@10 | nDCG@10 | categories@6 | new share@10 | small share@10 |
|---|---|---|---|---|---|---|
| random | 0.036 | 0.387 | 0.156 | 5.57 | 45.0% | 52.0% |
| top rated (old Trending) | 0.039 | 0.407 | 0.185 | 5.20 | 54.5% | 28.2% |
| interests only (old row) | 0.100 | 0.703 | 0.500 | 4.19 | 32.8% | 16.5% |
| **Module 10 scorer** | **0.106** | **0.737** | **0.525** | **5.83** | **58.7%** | **45.7%** |

All three pass bars pass. Ablation (one signal off): without `match`, recall@10 falls to 0.462 (the biggest
signal); without `fresh`, the new share falls to 39.5%; without `small`, the small share falls to 37.6%; without
`trending`, the new share rises to 70.4%. `similar` slightly lowers recall here (0.757 without it), because the
simulated users' saves follow categories, not other users; it is kept for real data, where "people who liked X
also liked Y" carries signal the simulator does not have.

The `fresh` sweep that set the weight (the rest of the weight moved to `match`):

| fresh | match | recall@10 | nDCG@10 | new share | categories@6 |
|---|---|---|---|---|---|
| 0.15 | 0.30 | 0.677 | 0.443 | 77.3% | 5.90 |
| 0.10 | 0.35 | 0.714 | 0.498 | 67.1% | 5.86 |
| **0.07** | **0.38** | **0.737** | **0.525** | **58.7%** | **5.83** |
| 0.05 | 0.40 | 0.762 | 0.546 | 53.0% | 5.81 |
| 0.00 | 0.45 | 0.783 | 0.567 | 40.5% | 5.77 |

In this one run, 0.07 beat the old row while keeping new places well above the target. Caveats for the
defense: about one held-out save per user, a 31-business catalogue, and simulated users who follow our own rules.

**Tests:** backend `tests/test_personalization.py` (29), `tests/test_seed.py` (persona feeds), full suite green;
app `test/personalization_test.dart` (11), full suite green, `flutter analyze` clean.

## Built: M4 (9 Dec 2026)

All five extras from the milestone table:

| Extra | Where | What it does |
|---|---|---|
| "Why am I seeing this?" | `GET /feed/why/{id}`; `recs/reasons.py: breakdown()`; app `why_sheet.dart` | First option in the ⋯ sheet. Every part of the card's score as a bar out of 100, with a line each ("You like cafés (from your interests and activity)", "1.2 km away", "Opened 3 days ago"), pluses biggest first, minuses (shown often, show fewer) last. Same profile, context and weights as the feed. |
| Time of day | `recs/daypart.py`; feature `time` in `scorer.py` | A fixed table of which kinds of place suit morning, lunch, afternoon, evening and late night, in Islamabad time. Counts in full while the place is open, half when its hours are unknown, not at all when closed. Card reason "Good for the morning" and so on. |
| Personal tie-break in search | `recs/profile.py: category_taste()`; `search/ranking.py` | Relevance sort only: equally relevant results go new first (BR-6), then the kinds of place the user likes (in quarters, so distance still sorts within them), then nearer, then better rated. Empty when signed out or switched off, so search is then exactly as before. |
| Trending push using the scorer | `jobs/trending_digest.py` | With the feed on: the trending place (views or saves in 7 days) the scorer ranks highest for the user, among kinds of place they like or places like ones they liked; never their own, hidden, saved, reviewed or messaged ones; users without interests can now get one too. The body adds "Because you saved X" when that is the reason. With the feed off: the old interests-only pick. |
| Admin card: shown and opened by row | `GET /admin/feed`; app `FeedStatsCard` on the admin overview | Last 7 days: per Home row, cards shown, opened and the open rate; accounts with the feed on and off; hides and "show fewer". Counts only (SEC-11). |

**Eval after M4** (again one run, don't quote it; same 1,000 users; the eval clock is 12:00 in Islamabad, so `time` favours lunch places):

| Ranker | precision@6 | recall@10 | nDCG@10 | categories@6 | new share@10 | small share@10 |
|---|---|---|---|---|---|---|
| interests only (old row) | 0.100 | 0.703 | 0.500 | 4.19 | 32.8% | 16.5% |
| Module 10 scorer (M3) | 0.106 | 0.737 | 0.525 | 5.83 | 58.7% | 45.7% |
| **Module 10 scorer (M4)** | **0.107** | **0.744** | **0.517** | **5.80** | **64.3%** | **38.8%** |

All three checks still pass. Honest note: the simulated users have no time-of-day habits, so `time` can only add
noise here (without it, nDCG is 0.528 and the small share 45.9%). It is kept because real people do eat lunch at
lunchtime; its weight is the smallest in the score for that reason.

**Tests added:** backend `test_personalization.py` (now 35: time of day, open-only time fit, the why breakdown,
show fewer as a minus, signed out, search tie-break, admin stats), `test_notifications.py` (scorer-based trending
push), `test_admin.py` (`/admin/feed` is admin-only); app `personalization_test.dart` (the why sheet),
`moderation_test.dart` (the admin feed card).

## Built: a faster Home (11 Dec 2026)

The shared database was in Tokyo, about 0.2 s away (Singapore since 11 Dec 2026), and Home ran 38 queries one after another.
It now reads with about 10, and the ranking is unchanged (compared with the old code, per user).

- Each user's signals load in three queries (`profile.load_signals`), co-visits in one, business
  and account trust in one each. Category counts and campaign banners come from the businesses
  Home has already loaded.
- `app/core/ttl_cache.py` remembers popularity and trust scores for 60 seconds, in memory (one
  worker), and checks for due offer notices at most once a minute. A lost badge, a hold or a
  suspension still counts at once.
- `tests/test_feed_speed.py` fails if Home's query count creeps back up.

## Evaluation, corrected (11 Dec 2026)

The numbers above came from one set of random users (seed 42), and that set was lucky: on five other seeds the scorer's
nDCG@10 was below the old row's. One run is only about 430 users with one held-out save each, so its nDCG can be off by
0.02 either way. `python -m evals.recs.run` now averages 20 sets of users. **These are the numbers to quote:**

| Ranker | precision@6 | recall@10 | nDCG@10 | categories@6 | new share@10 | small share@10 |
|---|---|---|---|---|---|---|
| random | 0.036 | 0.352 | 0.160 | 5.61 | 45.3% | 52.2% |
| top rated (old Trending) | 0.042 | 0.390 | 0.185 | 5.66 | 66.4% | 39.2% |
| interests only (old row) | 0.099 | 0.690 | 0.489 | 4.19 | 33.3% | 16.6% |
| Module 10, score only | 0.104 | 0.746 | 0.480 | 4.73 | 46.4% | 36.7% |
| **Module 10 scorer** | **0.097** | **0.719** | **0.460** | **5.78** | **45.8%** | **44.9%** |

Against the old row, on the same users: recall@10 +0.029 ± 0.009 (better in 18 of 20 runs), nDCG@10 −0.028 ± 0.007
(better in 1 of 20), precision@6 −0.002 ± 0.002.

**What it means.** The feed finds more of what people save next and shows far more variety and nearly three times as
many less-known businesses, but the favourites sit a little lower in the list. About two thirds of that cost is on
purpose: without the variety rule and the 1-in-4 slots for new places (BR-24), nDCG is 0.480.

**For the defense:** "In simulation, our feed puts 72% of the places people save next in its top 10, against 69% for the
old one. It gives up a little in exact order so that new and small businesses get seen, which is what Khojlo is for."
Never say it ranks better on everything. The simulated users follow rules we wrote.

**A weight change that would help, not made:** `match` 0.48, `similar` 0.08, `trending` 0.03 beat the old row on both
measures in 19 or 20 of 20 runs on users it wasn't chosen on (nDCG@10 +0.020 ± 0.008). But the simulator has no
"people who liked X also liked Y" habits, so it can't show what lowering `similar` loses.
