<p align="center">
  <img src="docs/brand/banners/khojlo-social-1200x630-cream.png" alt="Khojlo" width="640">
</p>

<h1 align="center">Khojlo</h1>

<p align="center"><b>Find the new, the small and the underrated near you, before everyone else does.</b></p>

<p align="center">
  <img alt="Status" src="https://img.shields.io/badge/status-preparing%20for%20launch-E3A73D?style=for-the-badge">
  <img alt="Platforms" src="https://img.shields.io/badge/Android%20%C2%B7%20iOS%20%C2%B7%20Web-1D6D5A?style=for-the-badge">
  <img alt="Last commit" src="https://img.shields.io/github/last-commit/iNoumanMalik/khojlo/main?style=for-the-badge&color=7A3350&label=last%20commit">
</p>

<p align="center">
  <img alt="Flutter" src="https://img.shields.io/badge/Flutter-3.47%2B-2B2620?style=flat-square&logo=flutter&logoColor=02569B">
  <img alt="Riverpod" src="https://img.shields.io/badge/Riverpod-2.6-2B2620?style=flat-square">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-backend-2B2620?style=flat-square&logo=fastapi&logoColor=009688">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.14-2B2620?style=flat-square&logo=python&logoColor=FFD43B">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-Alembic-2B2620?style=flat-square&logo=postgresql&logoColor=4169E1">
  <img alt="Maps" src="https://img.shields.io/badge/maps-MapLibre%20%2B%20OpenStreetMap-2B2620?style=flat-square&logo=openstreetmap&logoColor=white">
  <img alt="Push" src="https://img.shields.io/badge/push-Firebase-2B2620?style=flat-square&logo=firebase&logoColor=FFCA28">
</p>

Big chains are easy to find. The home bakery that opened last month, the tailor two streets away
and the café with no marketing budget are not. **Khojlo** is a discovery app for Pakistan that puts
new and small local businesses first, and gives their owners free tools to be found.

Khojlo started as our final-year project and passed its final evaluation in December 2026. We are
now getting it ready for real users.

## What it does

**For people looking for places**

- **A Home feed made for you.** It's ranked by what you like, how close a place is and what's new,
  and every card says why it's there ("Because you like cafés", "New this week · 1.2 km"). Turn it
  off or clear what it learned at any time.
- **Search, filters and compare.** Search by name, service or a local word such as `darzi`, filter
  by price, distance, rating and "open now", and compare places side by side.
- **A map** of everything around you, with directions.
- **Kai, the assistant.** Ask for "a quiet café with Wi-Fi in F-7" and Kai answers only from
  Khojlo's own listings, never from made-up facts.
- **Honest reviews.** Ratings weigh trusted reviewers more, and reviews from people who checked in
  at the place carry a "Visited" mark.
- **Chat with the business**, with live "typing…" and "Seen", plus offers, campaigns and saved
  lists.

**For business owners**

- List a business in a few minutes, free: photos, services and prices, hours and a map pin.
- Get **verified automatically** (email, a complete listing and a storefront photo).
- Run **offers and campaigns**, answer reviews and chats, and see how many people look.
- Every new place gets a fair share of the feed, so it can be found from its first day.

**Keeping it safe**

- Rules catch spam, scams and abuse in English, Roman Urdu and Urdu, and hold brand look-alikes
  until a person checks them.
- An admin panel handles reports, flags, warnings, suspensions and bans, and every action tells the
  person involved what happened and why.
- Private chats are never scanned, and AI never removes anything by itself.

## How it's built

| Part | Stack |
| --- | --- |
| App (`frontend/`) | Flutter 3.47+ with Riverpod and go_router: one code base for Android, iOS and web. Uses the `material_ui` and `cupertino_ui` packages. |
| API (`backend/`) | FastAPI, SQLAlchemy 2 and Alembic on PostgreSQL, with a WebSocket for live chat and notifications. |
| Maps | MapLibre with OpenStreetMap tiles (OpenFreeMap); Photon and Nominatim for addresses. No paid key needed. |
| Push | Firebase Cloud Messaging (optional). |
| Kai | A chain of free LLM providers that answer from the database only. No embeddings or vector store. |
| Home feed | A weighted, explainable score with co-visitation. No model training. |

The design source is `docs/design/Khojlo App.dc.html`: a floating 5-tab dock (**Home · Explore ·
Map · Chat · Business**) in Khojlo's colours (Ink, Cream, Gold, Emerald, Plum), set in Fraunces,
Plus Jakarta Sans and IBM Plex Mono.

## Getting started

### API

Needs Python 3.14 and PostgreSQL (Docker or a local install).

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then fill in the values (see docs/team_setup.md)
docker compose up -d            # or use a local PostgreSQL
alembic upgrade head            # after every pull
python -m app.db.seed           # demo data; safe to run again
uvicorn app.main:app --reload   # http://localhost:8000, API docs at /docs
```

Run the API as **one** process (no `--workers`): live chat and the rate limits are kept in memory.

### App

```bash
cd frontend
flutter pub get
flutter run --dart-define-from-file=dart_defines.json   # add -d chrome for the web
```

The app finds the API at `localhost:8000` on web and desktop, and at `10.0.2.2:8000` on the Android
emulator. On a real phone, tunnel the port with `adb reverse tcp:8000 tcp:8000` and run with
`--dart-define=KHOJLO_API=http://127.0.0.1:8000/api/v1`, or put `KHOJLO_API` in
`dart_defines.json`.

### Optional services

Each of these stays off until you add its keys; the rest of the app works without them.

- **Push notifications:** a Firebase service account for the API, and `google-services.json` and
  the web settings for the app.
- **Kai:** at least one free provider key in `backend/.env` (the chain is `KAI_PROVIDERS`).
- **In-app directions:** a free openrouteservice key.

Every key is listed in `backend/.env.example` and `frontend/dart_defines.example.json`, and
[docs/team_setup.md](docs/team_setup.md) says where to get it. Never commit real keys: this
repository is public.

### Demo accounts

After seeding, sign in with the password `password123` as `customer@khojlo.app`,
`owner@khojlo.app` or `admin@khojlo.app`. The [demo guide](docs/demo_guide.md) walks through every
feature.

## Tests

```bash
cd backend && pytest                            # in-memory SQLite, no PostgreSQL needed
cd frontend && flutter analyze && flutter test
```

Offline checks for the parts that rank and judge:

- `python -m evals.recs.run`: the Home feed on simulated users (about 2 minutes, no keys).
- `python -m evals.moderation.run`: the moderation rules on old and fresh examples.
- `python -m evals.kai.run`: Kai's answers (uses a provider's free quota).

## Running it

Daily jobs for a scheduler:

| Job | What it does |
| --- | --- |
| `python -m app.jobs.rating_refresh` | Recomputes ratings as reviewers' trust grows. |
| `python -m app.jobs.kai_purge` | Deletes Kai chats older than 30 days. |
| `python -m app.jobs.activity_purge` | Deletes feed activity and check-ins older than 90 days, and year-old records of removed listings. |
| `python -m app.jobs.trending_digest` | Sends each person a "Trending in …" notification. |

## Project layout

```text
backend/    FastAPI app, models, services, Alembic migrations, tests and evals
frontend/   Flutter app: lib/core (theme, widgets, network, router) and lib/features/<area>
docs/       requirements (SRS, SDD), design, brand, module records, demo guide, launch plan
```

[docs/README.md](docs/README.md) indexes the requirements, the design and one record per module
with its decisions and tests.

## Roadmap

What we're working on before launch is in [docs/launch_plan.md](docs/launch_plan.md).

## Team

Built by [iNoumanMalik](https://github.com/iNoumanMalik) and
[sayyam1864](https://github.com/sayyam1864). See all
[contributors](https://github.com/iNoumanMalik/khojlo/graphs/contributors).
