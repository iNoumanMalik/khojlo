# Team Setup: What to Share With a Teammate

Cloning the repository gives a teammate all the code, but not the private settings the app needs. This page lists exactly what to hand over, privately, so everyone's copy works the same way.

**Keep this page up to date.** Whenever a module adds a new key or config file, add a row here in the same change.

*Last updated: 6 Dec 2026 (Module 7: Kai provider keys).*

## At a glance

| File | In git? | Share it? | What it's for |
|---|---|---|---|
| `backend/.env` | No (gitignored) | **Yes, privately:** the values in the table below | The backend's settings and secrets: database, email, keys. |
| `backend/.env.example` | Yes | No need | Template for `backend/.env`. Placeholders only, never real values. |
| `backend/secrets/firebase-service-account.json` | No (gitignored) | **Yes, privately** | Lets the backend **send** push notifications through Firebase. |
| `frontend/dart_defines.json` | No (gitignored) | **Yes, privately** (or they build it from the example) | The app's build-time settings: Firebase web settings, Web Push key, map provider and Maps keys. |
| `frontend/dart_defines.example.json` | Yes | No need | Template for `frontend/dart_defines.json`. |
| `frontend/android/app/google-services.json` | Yes | No need | The Android app's Firebase and Google Sign-In settings. Public by design. |

"Privately" means a direct message to that teammate, or a shared password manager. Never a public channel, an email to a group, a screenshot, a GitHub issue or an AI chat.

## `backend/.env`: which values to share

Tell them to copy the template first (`cp backend/.env.example backend/.env`), then fill these in:

| Setting | Share? | Notes |
|---|---|---|
| `DATABASE_URL` | **Yes**, if they use the shared Supabase database | The Supabase connection URL. Any `%` in the password must be written as `%25`. Leave the default to use a local database instead. |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT` | No | How many database connections the API may hold (10 kept open, 30 more under load) and how long a request waits for one (10 s). Lower the first two if a hosted database refuses connections (Supabase's pooler has a cap). |
| `SECRET_KEY` | Optional | Signs login tokens. Each person's backend can have its own; generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. The template's placeholder only logs a warning in development, but the server refuses to start with it (or a key under 32 characters) when `ENVIRONMENT=production`. |
| `ENVIRONMENT` | No | Leave as `development` locally. `production` is for a deployment: it enforces the `SECRET_KEY` rule and hides `/docs`. |
| `GOOGLE_WEB_CLIENT_ID` | Yes | Needed for "Continue with Google". Not secret, but it has to be the right one. |
| `SMTP_*` | Yes, if they need real emails | The Gmail app password for verification and reset codes. Without it, no emails are sent. Mail to the demo accounts (`@khojlo.app`) and reserved test domains is never sent, only logged, so a ban or reset on a seed account can't bounce into the Gmail account. Tests never send email. To receive real mail, register an account with your own address. To make a second one like `you+owner@gmail.com`, set `ONE_ACCOUNT_PER_MAILBOX=false` first. |
| `OPENROUTESERVICE_API_KEY` | Yes, if they work on Directions | The in-app route preview. Free key from account.heigit.org (see the Module 6 plan). The API moved to `https://api.heigit.org/openrouteservice` (the old `api.openrouteservice.org` was shut down in Nov 2026); an old `OPENROUTESERVICE_URL` in `.env` is fixed automatically, but update it. Without it, Directions shows the straight-line distance and opens Google Maps. |
| `GROQ_API_KEY`, `CEREBRAS_API_KEY`, `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`, `GEMINI_API_KEY`, `COHERE_API_KEY`, `OPENROUTER_API_KEY` (and optionally `MISTRAL_API_KEY`, `DEEPSEEK_API_KEY`) | Yes, if they run Kai | Keys for the AI assistant (Module 7). One is enough; a provider without a key is skipped. Signup links are in `.env.example`. `KAI_PROVIDERS` sets the order (default `groq,cerebras,groq-fast,cloudflare,gemini,cohere,openrouter`; `groq-fast` is a second Groq model on the same key, with its own free quota). Free tiers are small, so more keys means fewer "Kai is busy" answers. Mistral works only after picking its free "Experiment" plan, and DeepSeek is paid (it needs credit), so both are left out of the default order: add them to `KAI_PROVIDERS` yourself. Each person uses their own keys. |
| `GOOGLE_MAPS_SERVER_KEY` | Only with `GEOCODING_PROVIDER=google` | Address lookup uses free OpenStreetMap services by default and needs no key. |
| `GOOGLE_APPLICATION_CREDENTIALS` | No: the default path is already right | Points to the Firebase key file below. |
| `REVIEW_MIN_ACCOUNT_HOURS`, `REVIEW_DAILY_LIMIT` | No | Review limits (Module 8): 24 hours and 5 a day. Set the first to 0 to sign up and review at once in a demo. |
| `REVIEW_NEEDS_VERIFIED_EMAIL`, `ONE_ACCOUNT_PER_MAILBOX` | No | Both `true`: a review needs a verified email, and one mailbox can have one account (`you+owner@gmail.com` counts as yours). Set either to `false` for your own testing. |
| `TRUST_HASH_KEY` | **Yes**, if they use the shared Supabase database | The key for hashing phone numbers of removed listings (Module 8). Empty uses `SECRET_KEY`; people on the same database need the same one, or the numbers won't match. |
| Everything else | No | Safe defaults are already in the template. |

## `backend/secrets/firebase-service-account.json`

- Put it at exactly that path. `GOOGLE_APPLICATION_CREDENTIALS` in `.env` already points there.
- Without it, that teammate's backend sends no push notifications; chat and everything else still work.
- It's the most sensitive file here, because it can send notifications as the project. Instead of passing the same file around, a teammate with Firebase access can make their own: Firebase Console → Project settings → Service accounts → Generate new private key.

## `frontend/dart_defines.json`

- Copy yours, or let them build it from `frontend/dart_defines.example.json`.
- `FIREBASE_*` and `FIREBASE_WEB_VAPID_KEY`: push notifications on the **web**. The values come from Firebase Console → Project settings → Your apps → Khojlo Web. They aren't secret (every browser receives them), but they're kept out of git so keys are handled one way throughout the project.
- `MAP_PROVIDER`: leave it as `maplibre` (OpenStreetMap maps, no key needed). `google` switches to Google Maps.
- `MAPS_API_KEY_WEB` and `MAPS_API_KEY_ANDROID`: only used with `MAP_PROVIDER=google`. Without them that mode shows a drawn preview map.
- Leave `KHOJLO_API` empty unless they run the backend on another machine (see the README for phones).
- Run the app with it: `flutter run --dart-define-from-file=dart_defines.json` (add `-d chrome` for the web).

## Accounts to add them to

| Service | Where | Why |
|---|---|---|
| Firebase / Google Cloud (`khojlo-c5ba0`) | Firebase Console → Project settings → Users and permissions | Only if they work on push notifications, Google Sign-In or Maps keys. |
| Supabase | Supabase dashboard → Project → Settings → Team | Only if they manage the shared database (running migrations). The `DATABASE_URL` alone is enough to use it. |
| GitHub | Repository → Settings → Collaborators | To push branches. |

## New teammate checklist

1. Clone the repository. Follow `README.md` for Python, Flutter and the database.
2. Receive `backend/.env` values, `backend/secrets/firebase-service-account.json` and `frontend/dart_defines.json`, privately.
3. Backend: `cd backend && alembic upgrade head && python -m app.db.seed && uvicorn app.main:app --reload`, run from inside `backend/` so the key file's relative path works.
4. App: `cd frontend && flutter pub get && flutter run --dart-define-from-file=dart_defines.json`.
5. Sign in with a demo account (`customer@khojlo.app` / `owner@khojlo.app`, password `password123`).

## Demo on a local copy of the database

Much faster than the remote database (Home in about 0.02 s instead of 1.6 s), and no internet is
needed for the data. `.env` stays as it is. From `backend/`, with PostgreSQL installed:

1. Start PostgreSQL: `brew services start postgresql@14`.
2. Copy the team's database: `python -m app.jobs.local_db`. It only reads the team's database, and
   rebuilds the local `khojlo_ai` from scratch, so changes made on the copy are lost. Run it
   again for fresh data.
3. Start the API on the copy:
   `DATABASE_URL=postgresql+psycopg2://localhost:5432/khojlo_ai uvicorn app.main:app`.

To go back, start the API as usual. Sign-in emails, push, Google sign-in, Kai and map tiles still
need the internet.

## If something leaks

| What leaked | Do this |
|---|---|
| Supabase database password | Supabase → Project Settings → Database → **Reset database password**; update `DATABASE_URL` for everyone. |
| Firebase service account key | Firebase Console → Project settings → Service accounts → Manage service account permissions → delete that key, then generate a new one. |
| `SECRET_KEY` | Generate a new one. Everyone gets signed out once. |
| Gmail app password | Google Account → Security → App passwords → revoke it, then create a new one. |
| Google Maps server key | Google Cloud Console → Credentials → regenerate or delete the key. |
| An AI provider key (Groq, Cerebras, Cloudflare, Gemini, Cohere, OpenRouter, Mistral, DeepSeek) | Open that provider's keys page, delete the key, create a new one, update `.env`. |
