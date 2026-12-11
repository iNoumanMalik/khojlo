# Quick Fixes Before the 100% Evaluation — Implementation Record

Status: **implemented** (5 Dec 2026, branch `fix/quick-fixes`). Requirements: SRS v1.3 **SEC-9** (sign-in throttling) and the UC-10 precondition (a customer can become an owner); SEC-3 (no way to reach the admin role).

The 5 Oct 2026 audit of the 60% build listed bugs and security gaps that were cheap to fix and had not been touched. They are done first, before the large 100% items (the Kai chatbot, personalization, deployment). Each one is small and independent.

| # | Problem found | Fix |
|---|---|---|
| 1 | The placeholder `SECRET_KEY` in `.env.example` lets anyone forge login tokens; `/docs` lists every endpoint. | `ENVIRONMENT=production` refuses to start with the placeholder (or a key under 32 characters) and serves no `/docs`, `/redoc` or `/openapi.json`. |
| 2 | `/auth/login` could be brute-forced. | Failed sign-ins are throttled (SEC-9). |
| 3 | Customers saw "Register your business", then got a 403: the headline owner feature was unreachable for Google sign-ups and anyone who picked "customer". | The button upgrades the account to business owner first. |
| 4 | `AuthController.bootstrap()` signed the user out on *any* error, including having no network. | A saved session the server can't confirm shows a "Can't reach Khojlo" screen with *Try again* and *Sign out*. |
| 5 | The Business tab opened only an owner's first business. | A switcher in the dashboard header, shown only with more than one business. |

## Decisions

| # | Question | Decision |
|---|---|---|
| 1 | How a customer becomes an owner | An explicit, idempotent endpoint, `POST /users/me/become-owner`. Owners and admins come back unchanged, so it can't downgrade an admin or reach the admin role (SEC-3). It does not need a verified email: business verification (Module 8) already checks the owner's email. |
| 2 | What the sign-in limit counts | **Failed** attempts only, per (client IP, email): 5 wrong passwords lock that pair for 15 minutes. A second counter limits one IP across all emails (30 failures). A success clears the pair's count. |
| 3 | Right password during a lockout | Refused too. Otherwise the lock would only slow down an attacker who needs to be right once. |
| 4 | Why per (IP, email) | Someone typing a victim's email from another address can't lock the victim out. The cost: a distributed attack on one account isn't limited. That needs Redis or a gateway rule at deployment. |
| 5 | Unknown emails | Counted like real ones, so a lockout never reveals which emails have accounts. Same message and the same 401. |
| 6 | Where the counts live | In memory, like the chat registry and the map lookup limiter: the API runs as one process. Behind a reverse proxy, start uvicorn with `--proxy-headers` so the IP is the visitor's. |
| 7 | `SECRET_KEY` guard | A new `ENVIRONMENT` setting (default `development`). Development only logs a warning, so teammates who copied `.env.example` aren't broken. |
| 8 | Offline launch | A new `AuthStatus.offline`. Only a 403 (suspended or banned) or a refused refresh token signs the user out. The token is kept through network errors, timeouts and server errors. |

## What was built

**Backend**
- `app/core/config.py`: `ENVIRONMENT`, `LOGIN_MAX_FAILURES` (5), `LOGIN_MAX_FAILURES_PER_IP` (30), `LOGIN_FAILURE_WINDOW_SECONDS` (900), `is_production`, `insecure_secret_key`, and `check_secret_key()`.
- `app/main.py`: `create_app(cfg)` (the module still exposes `app`). The startup check runs in the lifespan. Production passes `docs_url=None, redoc_url=None, openapi_url=None`.
- `app/core/rate_limit.py`: `FailureLimiter`, a sliding window of failed attempts per key with `retry_after`, `record`, `reset` and `clear`. It prunes expired keys, so a flood of random emails can't grow memory without limit.
- `app/api/auth.py`: one `_authenticate()` for `/auth/login` and the Swagger `/auth/login/form`, which used to repeat the check. A lockout returns 429 with `Retry-After` and "Try again in N minutes".
- `app/api/users.py`: `POST /users/me/become-owner`.

**App**
- `core/network/api_client.dart`: a failed token refresh used to clear the tokens on *any* error. It now clears them only when the server answers 401 or 403.
- `features/auth/auth_controller.dart`: `AuthStatus.offline`, the new `bootstrap()`, and `becomeOwner()`.
- `features/auth/presentation/connection_lost_screen.dart` and the `/offline` route. The router sends an offline session there and back to the home screen (or the saved deep link) once it recovers.
- `features/business/presentation/business_tab_screen.dart`: *Register your business* calls `becomeOwner()` for customers, then opens the stepper. A refusal is shown as a toast.
- `features/business/presentation/business_switcher_sheet.dart`, `selectedBusinessIdProvider`, and the switch control in the dashboard header. The sheet also has "Add another business".

## Tests

- Backend `tests/test_security_hardening.py`: sign-in lockout (lock after 5, right password refused during it, a success clears the count, per email, unknown emails, case-insensitive, per-IP limit, the form endpoint shares it); the limiter's window, `Retry-After` and memory bound; the `SECRET_KEY` guard (production refuses, development warns, a strong key is silent, the server won't start in production with the placeholder); `/docs` hidden in production and still served in development. `tests/test_become_owner.py`: customer to owner then a business can be created, idempotent for owners, admins stay admins, a token is required. `conftest.py` clears the limiter between tests.
- App `test/auth_bootstrap_test.dart` (8 tests): no token, valid session, no network, timeout and 5xx, a refused refresh, a 401 with tokens still saved, a suspended account, and retrying once the network returns. `test/business_tab_test.dart` (6 tests): the customer upgrade then the stepper, an owner going straight there, a refusal, and the switcher sheet.
- Totals: backend **341 passed** (was 316), app **148 passed** (was 134).

## Later fix: capital letters in emails (11 Dec 2026)

Emails were saved and compared exactly as typed, so someone who signed up as `Ali@example.com` couldn't sign in as `ali@example.com`, and got no reset code. Now sign-up saves small letters, and sign-in, sign-up, password reset and Google sign-in all ignore capitals (`Email` in `app/schemas/auth.py`, `_by_email()` in `app/api/auth.py`). Accounts saved with capitals before the fix still work, so there is no migration. Tests: the end of `tests/test_email_and_password_flows.py`.

## Still open (not part of this change)

- **Seeded admin** `admin@khojlo.app` / `password123` on the shared Supabase database: change its password or delete it there. An operations step, not code.
- Public `GET /media/{key}` (including storefront photos), JWT revocation and refresh rotation, the 409 on registering an existing email, HTTPS/WSS in deployment, and Android release signing.
- A distributed attack on one account (see decision 4) and several API workers (see decision 6) need a shared store such as Redis.
