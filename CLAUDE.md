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
- Don't use the shared Supabase database for manual testing. Use a throwaway SQLite file.

## Conventions

- **Shared database:** `backend/.env` points at the team's Supabase DB, which can be ahead of `dev`.
  Before adding an alembic migration or SRS IDs, check the DB's `alembic_version` and teammates'
  remote branches, then chain after them.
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
  live in `scorer.WEIGHTS`; after changing one, run `python -m evals.recs.run` (offline, simulated users,
  about 10 s) and keep its three checks passing. `user_events` (signed-in only, 90 days, purge:
  `python -m app.jobs.activity_purge`), "not interested" sheet, Account › Your feed (switch and clear),
  1 in 4 "For you" slots for new or less-seen businesses. Extras built 9 Dec: "Why am I seeing this?"
  (`/feed/why/{id}`), time of day (`recs/daypart.py`), a taste tie-break in search, the trending push
  via the scorer, and the admin "Home feed" card (`/admin/feed`). Demo personas: `maryam@khojlo.app` (cafés) and
  `danish@khojlo.app` (tailors). The "New" abuse rule plugs into `trust_factor()` only.
- **Trust and safety (Module 8 at 100%):** planned 10 Dec 2026, not built. Plan and decisions in
  `docs/development_roadmap/module8_trust_safety_plan.md` (the 60% build is in `module8_admin_moderation_plan.md`).
  Any LLM use goes through Kai's free chain, after 15 Dec. The proposed SRS v1.6 IDs (FR-35, BR-25, SEC-12,
  UC-19 onwards) are provisional: re-check before use.
- **Quick-fix record:** `docs/development_roadmap/quick_fixes_plan.md` (sign-in throttling,
  `SECRET_KEY` guard, customer-to-owner upgrade, offline launch, business switcher).

## Keep this file current

Update this file in the same change whenever a rule, command, convention or important decision
changes, and when the user gives a new standing instruction.
