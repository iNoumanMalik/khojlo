# Khojlo: instructions for Claude

Khojlo is a final-year project: an app for discovering new and small local businesses.
Monorepo: `backend/` (FastAPI, SQLAlchemy, PostgreSQL), `frontend/` (Flutter, Riverpod), `docs/`.
The 100% evaluation is on 15 Jan 2027. The GitHub repo is **public**.

## Rules (the user's own)

- **Don't commit or push code without permission.** Finish and verify the work, show what changed,
  then ask. This overrides a brief from another session that says "commit". Creating a branch when
  asked is fine.
- Stage files explicitly. Never `git add .` or `-A`.
- Work on a branch cut from the latest `dev`, never on `dev` itself. PRs go into `dev`.
- Never put secrets or real keys in code, docs, commits or PR text (the repo is public).
- `KHOJLO_PROJECT_MASTERY.md` is a local, gitignored handbook. Don't stage it or add it back to git.
- Explain things to the user in short, plain language, with a clear recommendation.

## Run and test

- Backend (from `backend/`, Python 3.14, venv in `.venv`): `pytest` (in-memory SQLite, no Postgres
  needed, about 4 minutes), `alembic upgrade head`, `python -m app.db.seed`,
  `uvicorn app.main:app --reload`. Run as ONE uvicorn worker: chat and the rate limiters live in memory.
- App (from `frontend/`, needs **Flutter 3.47+**): `flutter pub get`, `flutter analyze` (keep it at
  zero issues), `flutter test`, `flutter run --dart-define-from-file=dart_defines.json`.
- Use `material_ui` and `cupertino_ui`, not `package:flutter/material.dart`.
- Keep both test suites passing. Add tests with every change.
- Demo: `python -m app.jobs.local_db` copies the shared DB to a local `khojlo_ai` (steps in
  `docs/team_setup.md`).
- Don't use the shared Supabase database for manual testing. Use a throwaway SQLite file.

## Conventions

- **Shared database:** `backend/.env` points at the team's Supabase DB, which can be ahead of `dev`.
  Before adding an alembic migration or SRS IDs, check the DB's `alembic_version` and teammates'
  remote branches, then chain after them.
- **Few queries:** that DB is in Singapore (moved from Tokyo 11 Dec 2026), about 0.13 s per query. Load in bulk, never per business;
  `tests/test_feed_speed.py` caps Home's count. Numbers shared by everyone can use `core/ttl_cache.py`
  (60 s, plain values only, never one user's data).
- **Config:** when an `.env` key or config file is added or changed, update `backend/.env.example`
  (same layout as `.env`, placeholders only) and `docs/team_setup.md` in the same change.
- **Docs:** `docs/requirements/SRS.md` is the editable SRS; mark changes with a version tag such as
  (v1.3) and keep existing FR numbers stable. Each module has a record in
  `docs/development_roadmap/moduleN_*_plan.md`: decisions, plan, what was built, tests. Docs
  describe intent and may have drifted from the code: check the code, and flag or fix differences.
- **Design:** `docs/design/Khojlo App.dc.html` wins over the prose design notes. Navigation is a
  5-tab dock: Home, Explore, Map, Chat, Business. Brand assets are in `docs/brand/`.
- **Kai (Module 7):** record in `docs/development_roadmap/module7_kai_plan.md`; SRS v1.4 describes it
  (CO-6, CO-12, FR-13, FR-33, BR-23, SEC-10). Free LLM providers only for now (chain via
  `KAI_PROVIDERS`), no embeddings, no vector DB, no Redis. Tests use `FakeKai`, never a real key.
  General Kai, business Kai and owner notes are built (`businesses.kai_notes` is public text that
  Kai reads only through `get_business`). Eval: `python -m evals.kai.run --providers groq-fast`
  (43 cases; free Groq quota is small, so run it once a day, never before the demo). Left: re-run
  the `details` and `followups` groups, defense prep (M6). Roman Urdu is skipped (decided 6 Dec 2026):
  Kai is English-first.
- **Personalization (Module 10):** record in `docs/development_roadmap/module10_personalization_plan.md`;
  SRS v1.5 (FR-22, FR-34, BR-24, SEC-11). Core built 8 Dec 2026 in `backend/app/services/recs/`: a
  weighted, explainable score plus co-visitation; no ML training, no embeddings, no LLM (SEC-10). Weights
  live in `scorer.WEIGHTS`; after changing one, run `python -m evals.recs.run` (offline, about 2 min)
  and keep its four checks passing; quote only its 20-run averages (better recall, slightly lower nDCG). `user_events` (signed-in only, 90 days, purge:
  `python -m app.jobs.activity_purge`), "not interested" sheet, Account › Your feed (switch and clear),
  1 in 4 "For you" slots for new or less-seen businesses. Extras built 9 Dec: "Why am I seeing this?"
  (`/feed/why/{id}`), time of day (`recs/daypart.py`), a taste tie-break in search, the trending push
  via the scorer, and the admin "Home feed" card (`/admin/feed`). Demo personas: `maryam@khojlo.app` (cafés) and
  `danish@khojlo.app` (tailors). The "New" abuse rule plugs into `trust_factor()` only.
- **Trust and safety (Module 8 at 100%):** record in `docs/development_roadmap/module8_trust_safety_plan.md`
  (the 60% build is in `module8_admin_moderation_plan.md`); SRS v1.6 (FR-36, FR-37, FR-39, BR-25, BR-26). R1 built
  10 Dec 2026: text cleaner and word rules (`text_normalize.py`, `moderation_rules.py`), brand look-alikes held
  (`brands.py`, `hold_service.py`), hidden trust scores and reach (`trust_service.py`), trust-weighted ratings
  (`review_service.weighted_rating`), review rings (`ring_service.py`), admin trust card (`trust_metrics.py`), on-device
  chat tip (`chat/safety_tip.dart`). After changing a rule run `python -m evals.moderation.run`: the number to quote is
  the **fresh set (36%)**, never the tuned 100%; don't tune rules to `FRESH` or `BLIND`. Jobs:
  `python -m app.jobs.rating_refresh` (daily). AI never removes content; private chats are never scanned (SEC-5). Any LLM
  use goes through Kai's free chain, after 15 Dec.
- **Module 8, R2:** record in `docs/development_roadmap/module8_r2_plan.md`; SRS v1.7. On branch
  `feature/module8-trust-safety-r2`. **Run it on the `khojlo_r2` database, never `khojlo_ai`** (the demo's, which `.env`
  points at): put `DATABASE_URL=postgresql+psycopg2://localhost:5432/khojlo_r2` before each command. Merge into `dev` before 15 Dec
  only if everything passes on 13 Dec. Stage 2 built 11 Dec (FR-37, FR-19, SEC-13):
  one rule for "New" (`business_service.is_new_business`; every condition only takes it away), reserved names
  (`reserved_names.py`), records of removed listings (`tombstone_service.py`, 1 year), report weight, unchecked claims
  (`owner_claims.py`). Stage 1 built 11 Dec (FR-35, BR-28, SEC-12, UC-20): "I'm here" check-ins on
  Android (`check_in_service.py`, `frontend/lib/features/visits/`; the coordinates are never stored), "Visited" reviews
  (1.5 times), visitors confirming details, review limits (`REVIEW_MIN_ACCOUNT_HOURS`, 0 for a live demo). Left:
  stages 3 (catch cheats) and 4 (strikes, appeals); reserved IDs FR-38, BR-27, BR-29, UC-19.
  Tests on PostgreSQL: `TEST_DATABASE_URL=postgresql+psycopg2://localhost:5432/khojlo_r2_test pytest`.
  Loopholes in stages 1 and 2 closed 11 Dec (`tests/test_loopholes.py`, migration `b4e7a1d9c3f2`): a review needs a verified
  email and one mailbox has one account (`REVIEW_NEEDS_VERIFIED_EMAIL`, `ONE_ACCOUNT_PER_MAILBOX`). After merging, run the seed
  (it verifies the demo customers) and `flutter pub get` (`pinput` 7).
- **Quick-fix record:** `docs/development_roadmap/quick_fixes_plan.md` (sign-in throttling,
  `SECRET_KEY` guard, customer-to-owner upgrade, offline launch, business switcher).

## Keep this file current

Update this file in the same change whenever a rule, command, convention or important decision
changes, and when the user gives a new standing instruction.
