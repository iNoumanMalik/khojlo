<p align="center">
  <img src="docs/brand/banners/khojlo-social-1200x630-cream.png" alt="Khojlo" width="640">
</p>

<h1 align="center">Khojlo</h1>

<p align="center">
  <img alt="Modules" src="https://img.shields.io/badge/modules-10%2F10%20built-1D6D5A?style=for-the-badge">
  <img alt="Backend tests" src="https://img.shields.io/badge/backend%20tests-465%20passing-1D6D5A?style=for-the-badge&logo=pytest&logoColor=white">
  <img alt="App tests" src="https://img.shields.io/badge/app%20tests-192%20passing-1D6D5A?style=for-the-badge&logo=flutter&logoColor=white">
  <img alt="flutter analyze" src="https://img.shields.io/badge/flutter%20analyze-0%20issues-1D6D5A?style=for-the-badge">
</p>

<p align="center">
  <img alt="Flutter" src="https://img.shields.io/badge/Flutter-3.47%2B-2B2620?style=flat-square&logo=flutter&logoColor=02569B">
  <img alt="Dart" src="https://img.shields.io/badge/Dart-3.13%2B-2B2620?style=flat-square&logo=dart&logoColor=0175C2">
  <img alt="Riverpod" src="https://img.shields.io/badge/Riverpod-2.6-2B2620?style=flat-square">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-backend-2B2620?style=flat-square&logo=fastapi&logoColor=009688">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.14-2B2620?style=flat-square&logo=python&logoColor=FFD43B">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-Supabase-2B2620?style=flat-square&logo=postgresql&logoColor=4169E1">
  <img alt="SQLAlchemy" src="https://img.shields.io/badge/SQLAlchemy-Alembic-2B2620?style=flat-square&logo=sqlalchemy&logoColor=D71F00">
</p>

<p align="center">
  <img alt="Platforms" src="https://img.shields.io/badge/platforms-Android%20%C2%B7%20iOS%20%C2%B7%20Web-E3A73D?style=flat-square">
  <img alt="Maps" src="https://img.shields.io/badge/maps-MapLibre%20%2B%20OpenStreetMap-E3A73D?style=flat-square&logo=openstreetmap&logoColor=white">
  <img alt="Push" src="https://img.shields.io/badge/push-Firebase-E3A73D?style=flat-square&logo=firebase&logoColor=white">
  <img alt="Kai" src="https://img.shields.io/badge/Kai-grounded%20AI%20assistant-7A3350?style=flat-square">
  <img alt="Feed" src="https://img.shields.io/badge/feed-explainable%20ranking-7A3350?style=flat-square">
  <img alt="Last commit" src="https://img.shields.io/github/last-commit/iNoumanMalik/khojlo/dev?style=flat-square&color=7A3350&label=last%20commit%20(dev)">
</p>

An AI‑powered platform to discover, promote, and connect local businesses and customers.
Khojlo surfaces the new, the unusual and the underrated — before everyone else finds them.
All ten modules are built; the repository is working towards the **final (100%) evaluation** of
the Final Year Project.

- **Frontend:** Flutter + Riverpod (`frontend/`)
- **Backend:** FastAPI + PostgreSQL (`backend/`)
- **Design source of truth:** `docs/design/Khojlo App.dc.html` (Claude Design bundle → 19 iOS screens)
- **Documentation:** `docs/README.md` (requirements, design, roadmap and module records)
- **New teammate?** `docs/team_setup.md` lists the private files and settings to ask for

## Scope

Per `docs/development_roadmap/implementation_plan.md`, Modules 1–4 were built **production‑ready**
(full frontend + backend + validation + state + DB) for the 30% evaluation, Modules 5, 6, 8 and 9
for the 60% evaluation, and Modules 7 and 10 since. Each module's decisions, design and tests are in
its record under `docs/development_roadmap/` (index: `docs/README.md`).

| Module | Status |
| --- | --- |
| 1. User Authentication & Profile | ✅ Production (Flutter + FastAPI + Postgres) |
| 2. Business Registration & Management | ✅ Production |
| 3. Business Discovery Feed | ✅ Production, with push notifications |
| 4. Search / Filter / Compare | ✅ Production |
| 5. Reviews & Ratings | ✅ Production |
| 6. Maps & Location | ✅ Production |
| 7. AI Chatbot (Kai) | ✅ Production (general Kai, "Ask Kai about this place", owner notes; free LLM providers, answers only from the database) |
| 8. Admin & Moderation | ✅ Production (automatic verification, reports, rule-based flags); AI flagging at 100% |
| 9. Chat & Messaging | ✅ Production |
| 10. AI Personalization | ✅ Production (ranked Home feed with a reason on each card, "Not interested", "Why am I seeing this?", Account › Your feed) |

## Design system

Extracted verbatim from the design bundle: colours (Ink `#2B2620`, Cream `#FBF6EE`, Gold
`#E3A73D`, Emerald `#1D6D5A`, Plum `#7A3350`, Coral `#F2C9C1`), fonts (Fraunces / Plus Jakarta
Sans / IBM Plex Mono), frosted‑glass surfaces, and a floating 5‑tab dock
(**Home · Explore · Map · Chat · Business**). Implemented once in `frontend/lib/core/`.

---

## Running the backend

Requires Python 3.14 and PostgreSQL (Docker **or** a local install).

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # adjust DATABASE_URL if needed

# Option A — Docker Postgres
docker compose up -d

# Option B — local Postgres: create role/db "khojlo" (see .env)

alembic upgrade head                 # create / update schema (run after every pull)
python -m app.db.seed                # add / refresh demo data (safe, deletes nothing)
uvicorn app.main:app --reload        # http://localhost:8000  (Swagger at /docs)
```

Seeded logins (password `password123`): `owner@khojlo.app`, `customer@khojlo.app`,
`admin@khojlo.app`, the Module 10 personas `maryam@khojlo.app` (likes cafés and bakeries) and
`danish@khojlo.app` (likes tailors and clothing), plus demo reviewers such as
`ayesha.khan@khojlo.app` (Module 5).

> `python -m app.db.seed` is safe on the shared team database: it adds missing demo accounts
> and businesses and refreshes the demo owner's catalogue businesses, but never deletes a
> user or anyone else's business. `python -m app.db.seed --reset` wipes every user and
> business first — use it only on a local or disposable database.
>
> If the app says "Couldn't load your feed" while the backend is running, the database is
> probably missing a migration: the API logs a warning at startup, and `alembic upgrade head`
> fixes it.

Module 9 demo (chat): sign in as the customer on one device (or browser profile) and as the owner
on another, both against the **same** backend. Open a business → **Message**, and the owner's Chat
tab updates instantly with "typing…", "Seen" and a badge. The seed adds three demo conversations.
Push notifications need Firebase keys: see the manual steps in
`docs/development_roadmap/module9_chat_and_push_plan.md`. Before a demo,
`python -m app.jobs.trending_digest` sends everyone a "Trending in …" notification (with the
personalised feed on, the place is picked for each person by the Module 10 ranking). Run the API
as one process (no `--workers`), because live chat events, Kai's limits and the sign-in limits
are kept in memory.

Module 10 demo (personalised feed): sign in as `maryam@khojlo.app` on one device and
`danish@khojlo.app` on another. Home ranks the same businesses differently for each, and every
card says why ("Because you like cafés", "New this week · 1.2 km"). Tap **⋯** (or long-press) on a
card for **Why am I seeing this?** (every part of the score as bars), **Not interested** or **Show
fewer**, each with Undo. Scroll down for the endless **More for you** list. **Account → Your feed**
turns personalisation off or clears the activity it learned from. As the admin, the overview's
**Home feed** card shows how often each row is opened. The ranking is a weighted, explainable score
(no AI model); its offline test is `python -m evals.recs.run` (simulated users, about 2 minutes, no
keys). Details: `docs/development_roadmap/module10_personalization_plan.md`.

Module 7 demo (Kai): with at least one AI provider key in `backend/.env` (see
`docs/team_setup.md`), open **Explore → Ask Kai for ideas**, or **Ask Kai about this place** on a
business page. Kai answers only from Khojlo's database and shows the businesses it means as cards.
Without a key, Kai says it is not set up. Details: `docs/development_roadmap/module7_kai_plan.md`.

Offers & campaigns demo: open **Home** to see the campaign banners (Weekend Food Festival,
Grand Opening, Winter Special), tap one for its offers, and look for the **Active promotion** badge
on cards. As the owner, open **Business → Offers & promotions** to create offers (deal type, dates,
terms) and a campaign that promotes them.

Module 5 demo: as the customer, open any business, scroll to **Reviews** and tap **Write a
review** (confetti on submit). Open **See all** to sort, filter by stars and mark reviews helpful,
then check **Profile → My reviews**. As the owner, use **Business → Reviews & replies** to answer
reviews. Ratings everywhere come from real reviews.

Module 8 demo (admin & moderation): sign in as `admin@khojlo.app` and open **Profile → Admin
panel** (on the web it has a sidebar). The seed puts something in each queue: a spam review
caught by the automatic rules and reported twice, a fake "Khojlo support" chat the owner reported,
and a report about a listing. Open one and **Decide** (remove or keep, optionally warn, suspend or
ban the account). As the owner, open **Business → Verification**: verify the email, complete the
listing and take a storefront photo, and the Verified badge appears automatically. Customers can
report a listing from the bottom of any business page, and block a conversation from its menu.
Details: `docs/development_roadmap/module8_admin_moderation_plan.md`.

Trust and safety demo (Module 8 at 100%): still as the admin, **Overview** has a Trust card, and
**Spam & flags** starts with "Reviewing together": four new accounts gave the same three businesses
5★; remove their reviews in one click. Below it, what's already been taken down comes first: a "Kababjees Express" listing
held as a brand look-alike, and an Urdu review hidden for sharing a phone number. Any business page:
**Reviews → How it works** explains the trust-weighted rating. Details:
`docs/development_roadmap/module8_trust_safety_plan.md`. Old rules against new:
`python -m evals.moderation.run`.

Module 4 demo: sign in as the customer, open **Explore**, search `unstitched fabric` (the SDD
mockup's Abbottabad tailors), filter, tick two results and tap **Compare**. Allow location to see
distances. Owners can set a price range, opening hours and a map pin from the dashboard.

Photos, categories and profiles: as the owner, open **Business → Photos** to add a cover and a
gallery (the cover appears on every card; without photos the listing's colour is used). Try
**Edit business profile → Other** with your own description, or search a local term such as
`darzi`. Anyone can open **Profile → Edit profile** to set a photo, phone number and interests.
Photos are stored in PostgreSQL (SDD §5.1), resized on upload, and cropped automatically to fit
each card.

**Push notifications (optional).** Put the Firebase service account key at
`backend/secrets/firebase-service-account.json` and set `GOOGLE_APPLICATION_CREDENTIALS` in
`backend/.env`; without it, push is off and everything else works.

Run the API tests (in‑memory SQLite, no Postgres needed, about 4 minutes):

```bash
cd backend && source .venv/bin/activate && pytest
```

Daily clean-up jobs, for a cron after deployment: `python -m app.jobs.kai_purge` (Kai chats older
than 30 days), `python -m app.jobs.activity_purge` (feed activity and check-ins older
than 90 days, and year-old records of removed listings) and
`python -m app.jobs.rating_refresh` (ratings, because a reviewer's trust grows with time; run it
once after deploying Module 8's trust and safety too).

## Running the frontend

Requires Flutter 3.47+ (Dart 3.13+): the app uses the `material_ui` and `cupertino_ui` packages that replace `package:flutter/material.dart`. Run `flutter upgrade` if `flutter pub get` complains about the SDK version.

```bash
cd frontend
flutter pub get
flutter run                          # or: flutter run -d chrome
flutter analyze                      # clean
flutter test
```

The app resolves the API base URL per platform (`localhost:8000` on web/desktop,
`10.0.2.2:8000` on the Android emulator). Override with
`--dart-define=KHOJLO_API=http://<host>:8000/api/v1`.

**On a physical Android phone** `10.0.2.2` doesn't exist, so point the app at the PC:

- *Over adb (USB or wireless debugging), recommended.* Tunnel the phone's port 8000 to the PC.
  No firewall change is needed, and the server stays private. Re-run `adb reverse` whenever the
  phone reconnects.

  ```bash
  adb reverse tcp:8000 tcp:8000
  flutter run --dart-define=KHOJLO_API=http://127.0.0.1:8000/api/v1
  ```

- *Over Wi-Fi without adb.* Run the backend with `uvicorn app.main:app --reload --host 0.0.0.0`,
  allow inbound TCP 8000 in Windows Firewall on a **Private** network, and run with
  `--dart-define=KHOJLO_API=http://<PC's Wi-Fi IP>:8000/api/v1`. The IP can change when the
  router reassigns it.

You can put `KHOJLO_API` in `dart_defines.json` instead of passing it on each run.

**Push notifications (Module 9).** Android uses `android/app/google-services.json`. The web needs
the Firebase web app settings and the Web Push key in `dart_defines.json` (see
`dart_defines.example.json`); without them web push stays off. Setup:
`docs/development_roadmap/module9_chat_and_push_plan.md` → "Your manual steps".

**Maps (Module 6).** The map is MapLibre with OpenStreetMap vector tiles from OpenFreeMap, styled
in Khojlo's colours (`frontend/assets/maps/khojlo_style.json`, built by
`frontend/tool/build_map_style.py`). It needs no key and runs on Android, iOS and web. Google Maps
is still available with `MAP_PROVIDER=google` plus its keys in the gitignored
`frontend/dart_defines.json`. Address lookup uses free OpenStreetMap services (Photon and Nominatim)
through the backend; `GEOCODING_PROVIDER=google` plus `GOOGLE_MAPS_SERVER_KEY` switches it to Google.
Directions opens an in-app route preview (openrouteservice); it needs `OPENROUTESERVICE_API_KEY`
in `backend/.env` (free key, steps in the Module 6 plan).
Details are in `docs/development_roadmap/module6_maps_location_plan.md`.

## End‑to‑end demo path

Register a **business owner** → complete the registration stepper → the business appears in the
Discovery feed → register a **customer** → save it → see it in Saved/Profile → open Business
Detail → **Message** it (the owner sees it live in the Chat tab) → tab through Explore / Map / Chat /
Business and the prototype screens.
