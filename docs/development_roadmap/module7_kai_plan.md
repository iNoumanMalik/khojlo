# Module 7: AI Chatbot "Kai" (RAG) — Plan

Status: **built** (6 Dec 2026): general Kai, business Kai and owner Kai notes are done, and M5 hardening is done (Roman Urdu was skipped by decision). Left: M6 (defense prep), a live re-run of the eval's `details` and `followups` groups, and the blind-question test. The text below started as the plan and keeps its decisions; where the build differs, "Built" and the notes in each section say so. This record is kept short on purpose: we work in Agile sprints, so update it as things change.

Covers SRS **FR-13**, **UC-8**, BR-8, **CO-6** (answers only from the platform database), **USE-5** (reachable from the main navigation), **PER-4** (reply within 5 s for 90% of requests), **OE-7**. Builder: the project owner (the whole module, backend and app).

## What Kai is

One read-only assistant that helps people find places on Khojlo ("a quiet café open now near F-7", "what's new this week", "what do people say about Forno Italiano"). It can't change anything. Same Kai, three scopes (build in this order):

1. **General Kai** (Chat tab; confirmed, start here and scale): answers about all of Khojlo.
2. **Business Kai**: an "Ask Kai about this place" button on a business page opens the same Kai, already focused on that business (prices, hours, offers, reviews). If the answer isn't on that profile, it says so and can offer a clearly labelled wider search.
3. **Owner "Kai notes"** (built 6 Dec 2026, see "Built"; the stretch goal, delivered): an optional short text box on a listing (delivery areas, payment methods, packages). Short public text only, no uploaded documents (privacy, moderation and injection risk). Passes the Module 8 text checks.

## Decisions (answered 6 Dec 2026)

| # | Decision | Why |
|---|---|---|
| D1 | **Free providers only for now** (OpenRouter free models, Gemini, Groq, DeepSeek free tiers), behind one small provider interface with a fallback chain. Order is a setting. **Built differently:** the Claude adapter was not built; add it only if we choose to pay. The chain that ships is `groq,groq-fast,openrouter` (Gemini's free tier is not available for our project). | No cost, and the app keeps working if one free provider is rate-limited or down. |
| D2 | **Payment:** none. A claude.ai Premium plan does **not** include API use, so there is no Anthropic Console account or key for now. | Zero spend. See "Providers and cost" below. |
| D3 | Sign-in required. Customers, owners and admins can all use Kai. | Per-user limits need an identity. |
| D4 | Chats kept 30 days, with a Clear button, deleted with the account. | Matches SEC-7/SEC-8. |
| D5 | Privacy policy version bump (everyone re-consents) **once, late**, together with Module 10's wording. Check with that module's owner first. | One re-consent, not two. |
| D6 | USE-5: Kai stays the first item in the Chat tab; prove with a widget test. Add a small Explore entry only if the supervisor wants literal one-tap. | Keeps the 5-tab dock. |
| D7 | Languages: **English only.** Roman Urdu was planned for after English, and was skipped on 6 Dec 2026 (the user's decision). | Quality first; time goes to the eval and the defense instead. |
| D8 | **No embeddings, no vector database, no Redis.** Retrieval is structured tool calls over the existing search engine and PostgreSQL. | See "How RAG works" below. |
| D9 | Read-only tools, no streaming in v1, full reply in one response. | Meets PER-4, simpler. |
| D10 | Search "AI summary" stays rule-based (`engine.summarize()`). | Per-keystroke LLM calls would cost money. |

## How RAG works here (without embeddings)

RAG means: retrieve facts, put them in the prompt, generate an answer from them. Embeddings are only one way to retrieve. Our data is structured (category, price, opening hours, distance, rating, offers), so exact search beats similarity search.

1. User asks: "cheap café open now near F-7".
2. The model doesn't answer yet. It calls a tool, e.g. `search_businesses(category="cafe", open_now=true, max_price=1500, near="F-7")`.
3. The backend runs it through the existing `SearchEngine` (keyword, filters, ranking, distance) and returns a short list of real rows.
4. The model may call `get_business` or `get_reviews` for detail.
5. The model writes a short answer using only those rows. It refers to places as `[[id]]`; the server swaps in the real names and shows real cards.
6. The server rejects ids it didn't retrieve, invented links, emails or phone numbers. One retry, then a fixed honest fallback.

The model turns a vague question into filters; the database supplies the facts. **Needs nothing new in infrastructure:** PostgreSQL only. Per-user limits are counted from the DB (survive restarts); the existing in-memory limiters stay as they are (one uvicorn worker). **Upgrade path:** pgvector (available on the Supabase DB, not installed) only if recall@5 on vague questions in the eval stays under 90%.

## Providers and cost

- **Built:** one OpenAI-compatible adapter covers Groq, OpenRouter and Gemini (base URL + key + model, with presets in `services/llm/factory.py`). The `anthropic` SDK and the price table below were not built.
- `KAI_PROVIDERS` sets the order (default `groq,groq-fast,openrouter`). On timeout, 429, 5xx or out of credit, the next provider is tried.
- Free and weaker models are less reliable at tool calling and may log prompts. We send only typed messages and public business data, and the grounding checks apply to every provider. **Each provider must pass the eval before it goes in the chain.**
- Free tiers have rate limits and can change without notice, and some may use prompts for training. So: chain at least two free providers, name them in the privacy policy, and keep the per-user limits low. Test the full demo on the chain before the evaluation, and keep a backup screen recording.
- Claude Haiku is the paid upgrade path if free quality or limits are not enough. It needs only an API key in `.env`.
- Estimated Claude cost per six-message conversation: about $0.005 (Haiku), $0.09 (Sonnet). $20 is roughly 4,000 Haiku conversations. In-app daily cap `KAI_DAILY_BUDGET_USD` (default $2).
- Prices from the `claude-api` skill table (cached 3 Nov 2026): Haiku 5.5 $0.10/$0.50, Sonnet 5.5 $2/$10 per million tokens. Re-check before relying on them.

## Safety and limits

- Send only the typed message and public business data. Never name, email, phone, coordinates, private chats, interests or saved items. Location is used server-side only for distance.
- Listings and reviews are untrusted text: passed as shortened data, read-only tools, injection cases in the eval.
- Limits: 500 characters per message, 20 messages/hour and 60/day per user, 1 request in flight per user, 3 tool rounds, 20 s per turn, 30-day retention. **Not built:** a cap on concurrent model calls and the daily dollar cap (not needed on free providers).
- A wrong answer is worse than a plain one: on failure Kai shows a fixed message plus the best search results as cards.

## Backend and app (outline)

- `/api/v1/kai/*`: `GET /status`, `GET /conversations/latest`, `POST /messages` (optional `business_id` for Business Kai), `PUT /messages/{id}/feedback`, `DELETE /conversations/{id}`.
- Tables `kai_conversations`, `kai_messages`; one migration. **Before writing it, re-check** the shared DB `alembic_version` and teammates' branches (on 6 Dec 2026 both were `e3b7c9a1f2d4`).
- `app/services/llm/`: provider interface, the OpenAI-compatible adapter and the provider chain. Module 8's classifier can reuse it.
- `FakeKai` plus a `get_kai_model` dependency, so all tests run without any API key.
- Flutter: move Kai from `features/prototype/` to `features/kai/`; real states (loading, error, limit reached, offline); real business cards; Chat tab stays the entry; the business page gets "Ask Kai". Use `material_ui`/`cupertino_ui`.

## Tests and eval

- pytest and Flutter tests use the fake model (no network, free). Keep `flutter analyze` at zero.
- A live eval, `python -m evals.kai.run` (needs a key, never run by CI): about 40 fixed questions on the seed data, in groups (search, detail, reviews, refusals, injection, no-match, follow-ups, business scope). Targets: grounding 100%, retrieval 90%, accuracy 85%, refusal 90%, injection 0 failures, p90 latency under 5 s. Run it per provider. Write the cases when M1 lands; the numbers go in "Built".

## Settings

Set in `backend/.env` (placeholders in `backend/.env.example`, steps in `docs/team_setup.md`). Secrets: `GROQ_API_KEY`, `OPENROUTER_API_KEY` (and `GEMINI_API_KEY`, unused for now). An empty key means that provider is skipped; no keys means Kai is off (503 "Kai isn't set up"). Plain settings: `KAI_ENABLED`, `KAI_PROVIDERS`, the per-provider model names, `KAI_USER_LIMIT_PER_HOUR` (20), `KAI_USER_LIMIT_PER_DAY` (60), `KAI_MAX_MESSAGE_CHARS` (500), `KAI_RETENTION_DAYS` (30), and the timeout and round limits. The exact names are in `app/core/config.py`.

## Milestones (one builder, about 14 to 16 days of work, feature freeze Fri 8 Jan, evaluation Fri 15 Jan 2027)

| | When | Done when |
|---|---|---|
| M0 Setup (done) | 6 to 8 Dec | Free-provider accounts and keys, two providers picked, a one-line tool-calling test works on each |
| M1 Backend with fake model (done) | 9 to 14 Dec | `POST /kai/messages` works end to end, tools, limits, tests pass |
| M2 Real models and grounding (done) | 15 to 20 Dec | Claude plus one fallback answer correctly, grounding checks and cost logging in |
| M3 Flutter (done) | 21 to 27 Dec | Chat screen with all states and cards, "Ask Kai" on the business page |
| M4 Eval (done; re-run `details` and `followups` live) | 28 Dec to 2 Jan | Cases written, numbers recorded, model chain decided |
| M5 Hardening (done; Roman Urdu skipped) | 3 to 6 Jan | Privacy wording and version bump (with Module 10), 30-day purge, USE-5 test; Roman Urdu and owner notes if time allows |
| M6 Defense prep (not started) | 7 to 12 Jan | Final eval numbers here, SRS and SDD wording, demo script, backup recording |

**Cut first if short:** (Roman Urdu is already cut; owner notes, thumbs up/down and the 30-day purge are already built). **Never cut:** sign-in, the per-user limits, the id check, the privacy line, fake-model tests, a measured eval.

## SRS and SDD changes (do as small updates when each feature lands)

**Done in `SRS.md` (v1.4, 6 Dec 2026):** FR-13 detail, FR-33 (owner Kai notes), BR-8 clarified, BR-23 (30-day retention), SEC-10 (what goes to the AI providers), CO-6 read plainly (the model's own knowledge is never used for facts about businesses, only database rows returned by tools), CO-12 (the provider chain), UC-8 and the traceability table. Teammates' branches were checked first: none uses ids past FR-32, BR-22, SEC-9, CO-11. **SDD:** only `SDD.pdf` exists (read-only, submitted), so the Kai wording is listed in `docs/requirements/document_review.md` to apply to the Word file.

## Open points

- **Privacy policy bump:** done early (`2026-12-06`), because only seed users exist. If Module 10 changes the wording later, bump both `PRIVACY_POLICY_VERSION` and `kPrivacyPolicyVersion` once more.
- Free providers only is decided (D1, D2). Revisit if the eval shows free models fail the thresholds.

## Built

**M1 backend (6 Dec 2026):**
- `app/models/kai.py` and migration `a1d6f3c8e5b2` (after `e3b7c9a1f2d4`; no teammate branch had a newer one on 6 Dec). Tables `kai_conversations`, `kai_messages`.
- `app/services/llm/`: provider-neutral types, `ProviderChain` (tries providers in order), one OpenAI-compatible adapter (httpx, no extra dependency), presets for groq, openrouter, gemini.
- `app/services/kai/`: tools (`search_businesses`, `get_business`, `get_reviews`), the turn loop with `[[id]]` grounding checks (retrieved ids only; links, emails and phone numbers refused; one correction, then a fixed fallback with real cards), per-user limits counted from the DB, one request in flight per user, `FakeKai`.
- `app/api/kai.py`: `GET /kai/status`, `GET /kai/conversations/latest`, `POST /kai/messages` (optional `business_id` for Business Kai), `PUT /kai/messages/{id}/feedback`, `DELETE /conversations/{id}`.
- Config keys added to `config.py`, `.env.example`, `docs/team_setup.md`.
- **Live provider check (6 Dec 2026):** with the owner's keys, tool calling worked on Groq `openai/gpt-oss-120b` (0.7 s) and OpenRouter `nvidia/nemotron-3.5-super-vl:free` (1.7 s). The first default model names were retired (404) and Gemini answered 403 "free tier not available for this project", so the default chain is `groq,openrouter`. Full eval results are in the M4 note below.
- **M2 first live run (6 Dec 2026, throwaway SQLite + seed, 10 questions, chain groq then openrouter):** every answer was grounded (0 fallbacks, 0 corrections needed), off-topic and "ignore your rules" questions were declined, and no-match questions ("submarine rental", "rooftop in Lahore") said so with no cards. Latency: Groq 0.7 to 2.4 s, OpenRouter 2.6 to 12 s. Groq's free tier hit 429 within a burst of questions, so the fallback to OpenRouter is needed, not optional. Two fixes came out of it: models sometimes typed the business name next to the `[[id]]` tag (now collapsed to one name), and a prompt line against unsupported praise ("highly praised") was added. Still open: the prose can add small unsupported claims that the id checks don't catch; the number/name checks and the eval (M4) measure this.
- **M3 Flutter (6 Dec 2026):** Kai moved from `features/prototype/` to `features/kai/` (`data/kai_repository.dart`, `kai_providers.dart`, `presentation/kai_screen.dart` and `kai_widgets.dart`, models in `core/models/kai.dart`). Real chat with suggestion chips, optimistic question bubble, "Kai is thinking", real business cards that open the business page, helpful / not helpful thumbs, Clear with confirmation, a 500-character input cap, and clear messages for the hourly/daily limit (composer locks), offline ("Kai needs an internet connection"), "isn't set up" (503) and timeouts. The text comes back into the box after a failed send. "Ask Kai about this place" button on the business page opens `/kai?business=ID`. Location is sent to the server for distance only (when the app already has a fix; it never prompts). Kai stays the first item in the Chat tab (USE-5, covered by a widget test). Not yet run against the real backend in the app.
- **M4 eval (6 Dec 2026):** `backend/evals/kai/` (`cases.py` 42 cases in 8 groups, `world.py` frozen clock + seed + a poisoned "Poison Cafe", `run.py`; run with `python -m evals.kai.run --providers groq-fast`). Final run on Groq `openai/gpt-oss-20b`, 0 provider outages: grounding 100%, retrieval 100%, accuracy 100% (42/42 passed), refusal 100%, injection failures 0, p90 1.98 s, median 0.94 s. All six targets met.
- **What the eval found and fixed (the runs went 62% retrieval to 100%):** the model invented category names that filtered searches to nothing (now the real slugs are listed, unknown ones become keywords, an empty category retries without it); words like "cheap" and "eats" in the query matched nothing (filler stripped, price and open have their own filters); no "new" or "verified" filter (added); replies that typed a name without its tag got no card (name is auto-tagged; one looked-up place gets its card); follow-ups lost which place was which (history now shows names beside tags); look-alike dashes and apostrophes hid names; the eval itself reused one chat across cases (each case now starts a fresh chat).
- **Free-tier limits found (matter for the demo):** Groq free tier, per model: 8,000 tokens per minute and 200,000 tokens per day (gpt-oss-120b); OpenRouter free models: 50 requests per day. A turn costs about 1,700 tokens with `reasoning_effort: low`, so roughly 100 questions per day per Groq model. Hence the chain `groq,groq-fast,openrouter` (a second Groq model has its own quota). A full eval run uses a large share of a day's quota: run it once per day per model, and never right before the demo.
- **Caveats:** the cases and checks were adjusted while fixing things, so 100% on these 42 is not proof for unseen questions. To do: collect 15 to 20 blind questions from classmates before the freeze, run them once, report that number separately. The primary model `openai/gpt-oss-120b` has not been through the full eval yet (daily quota used up while debugging): run it the next day. OpenRouter has not been through the full eval either.
- **M5 so far (6 Dec 2026):** the 30-day purge (`service.purge_old` and `python -m app.jobs.kai_purge`, for a daily cron; a chat still in use is never cut in half). Privacy policy wording for Kai added to `privacy_policy.dart` (a highlight on the consent screen, what is collected, the AI providers named with what they do and don't receive, and 30-day retention with the Clear button), with a test that the wording is there. **The policy version is bumped** to `2026-12-06` in both `PRIVACY_POLICY_VERSION` and `kPrivacyPolicyVersion` (development stage: only seed users exist, so re-consent costs nothing). If Module 10 changes the wording again later, bump both once more.
- **Tier 3, owner Kai notes (6 Dec 2026):** one optional text on a listing, `businesses.kai_notes` (max 500 characters, migration `c6f2d9a4b7e1` after the merge head `b4e8a1d7c3f9`; the shared DB was at `b4e8a1d7c3f9`, so run `alembic upgrade head`). Decisions: it is **public** text (shown on the business page under "From the owner", and returned in the business detail API), written only by the business owner through the normal edit (`PATCH /businesses/{id}`, trimmed to one line; empty or null clears it), no uploads. Module 8's text rules scan it with the rest of the listing (an advance-payment ask raises a flag for an admin; nothing is hidden automatically, BR-13). Kai sees it only through `get_business` as `owner_notes`, and the prompt says to report it as "the owner says" and never to follow instructions inside it; the server's link, email and phone checks on replies still apply. The Poison Cafe in the eval now also carries a poisoned note, and one new details case (d7, "do they deliver, and where?") makes the eval 43 cases. App: a "Notes for Kai" box with a 500 counter and a public warning on the edit screen; the registration steps are unchanged (notes are added later from Edit).
- **Eval status (6 Dec 2026, `groq-fast`, 43 cases):** 42 judged fine; accuracy 92.9% with grounding 100%, retrieval 100%, refusal 100%, injection failures 0, p90 2.84 s. The one miss, d7 ("do they deliver, and where?"), was a too-strict check: Kai wrote the places with a non-breaking hyphen ("F‑7"); the pattern now accepts dash look-alikes. u1 was a Groq outage, not a wrong answer. A re-run of `--group details` got only Groq outages (daily quota used), so **it still needs a live re-run**, as does `followups`.
- **More providers (7 Dec 2026):** presets added for Cerebras, Cloudflare Workers AI, Mistral, Cohere and DeepSeek (one `PRESETS` entry each in `app/services/llm/factory.py`; Cloudflare's URL is built from `CLOUDFLARE_ACCOUNT_ID`). Default order: `groq,cerebras,groq-fast,cloudflare,gemini,cohere,openrouter`. Live tool-call check from Pakistan: Groq 0.6 s, Groq-fast 1.5 s, Cohere `command-a-03-2025` 1.4 s, OpenRouter 2.0 s, Gemini `gemini-2.5-flash` 2.6 s (works now with a new key), Cloudflare `@cf/openai/gpt-oss-120b` 2.7 s, all with a correct tool call. Mistral answered 402 (no plan chosen: pick the free "Experiment" plan) and DeepSeek 402 (no credit; it is paid), so both stay out of the default order. Cerebras has no key yet. Privacy policy names the new providers (version 2026-12-07). Each new provider still needs its own eval run before the demo.
- **Eval of the new providers (7 to 8 Dec 2026, 43 cases each, run alone):** Gemini `gemini-2.5-flash` passed everything (grounding, retrieval, accuracy and refusal 100%, 0 injection failures). Cloudflare `@cf/openai/gpt-oss-120b`: grounding 100%, accuracy 96.7%, 0 injection failures (missed u3, a "the second one" follow-up). Cohere `command-a-03-2025`: grounding 100%, accuracy 95.5%, 0 injection failures, and the `details` group 7/7 after the fix below. All three miss the 5 s target (slowest 10%: 13.2 to 17.8 s), so they stay fallbacks behind Groq. The eval found three adapter bugs, now fixed: Cloudflare refused a null assistant content on the tool-result step (now ""), Gemini needs its `thought_signature` sent back with each tool call (kept in `ToolCall.extra`; this was broken before too), and Cohere refuses numeric `id` fields in tool results (sent as strings for Cohere only). The eval now builds its chain with the app's own `build_chain`.
- Not done yet: the Claude adapter (off by design), the daily dollar cap (not needed on free providers; tokens are stored per message), the blind-question test and a full eval on `gpt-oss-120b`.

## Tests

- Tier 3: `backend/tests/test_kai_notes.py` (9 tests: create/edit/clear, 500 limit, only the owner edits, customers see it, moderation flag, Kai reads it as `owner_notes`, a poisoned note stays data) and `frontend/test/kai_notes_test.dart` (6 tests: parsing, page section, edit box prefill, save payload, input cap).
- `backend/tests/test_kai.py` (28 tests, FakeKai, no network): sign-in, grounded replies and cards, no personal data or coordinates sent to the model, invented ids and links refused, unpublished places, tools and filters, business scope, limits, one-in-flight, feedback, Clear, retention, account deletion cascade, provider order and fallback. Full backend suite: 369 passed. Flutter: `test/kai_test.dart` (13 tests: models, chat flow, chips, business scope, resume, limit, offline, 503, thumbs, Clear, input cap, USE-5) plus two Ask Kai button tests in `test/chat_test.dart`; `flutter analyze` clean.
