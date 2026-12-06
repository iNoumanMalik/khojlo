# Module 7: AI Chatbot "Kai" (RAG) — Plan

Status: **planned** (6 Dec 2026, revised the same day after the owner's answers). Nothing is built yet: the 60% build only has a prototype with canned answers in `frontend/lib/features/prototype/kai_screen.dart`. This record is kept short on purpose: we work in Agile sprints, so update it as things change. Fill in "Built" and "Tests" as milestones land.

Covers SRS **FR-13**, **UC-8**, BR-8, **CO-6** (answers only from the platform database), **USE-5** (reachable from the main navigation), **PER-4** (reply within 5 s for 90% of requests), **OE-7**. Builder: the project owner (the whole module, backend and app).

## What Kai is

One read-only assistant that helps people find places on Khojlo ("a quiet café open now near F-7", "what's new this week", "what do people say about Forno Italiano"). It can't change anything. Same Kai, three scopes (build in this order):

1. **General Kai** (Chat tab; confirmed, start here and scale): answers about all of Khojlo.
2. **Business Kai**: an "Ask Kai about this place" button on a business page opens the same Kai, already focused on that business (prices, hours, offers, reviews). If the answer isn't on that profile, it says so and can offer a clearly labelled wider search.
3. **Owner "Kai notes"** (stretch, only if time allows): an optional short text box on a listing (delivery areas, payment methods, packages). Short public text only, no uploaded documents (privacy, moderation and injection risk). Passes the Module 8 text checks.

## Decisions (answered 6 Dec 2026)

| # | Decision | Why |
|---|---|---|
| D1 | **Free providers only for now** (OpenRouter free models, Gemini, Groq, DeepSeek free tiers), behind one small provider interface with a fallback chain. Order is a setting. The Claude adapter is built too (Haiku 5.5, then Sonnet 5.5 only if needed) but stays off until we choose to pay. | No cost, and the app keeps working if one free provider is rate-limited or down. |
| D2 | **Payment:** none. A claude.ai Premium plan does **not** include API use, so there is no Anthropic Console account or key for now. | Zero spend. See "Providers and cost" below. |
| D3 | Sign-in required. Customers, owners and admins can all use Kai. | Per-user limits need an identity. |
| D4 | Chats kept 30 days, with a Clear button, deleted with the account. | Matches SEC-7/SEC-8. |
| D5 | Privacy policy version bump (everyone re-consents) **once, late**, together with Module 10's wording. Check with that module's owner first. | One re-consent, not two. |
| D6 | USE-5: Kai stays the first item in the Chat tab; prove with a widget test. Add a small Explore entry only if the supervisor wants literal one-tap. | Keeps the 5-tab dock. |
| D7 | Languages: **English first**. Roman Urdu planned and built after English works. | Quality first, then reach. |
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

- `anthropic` SDK for Claude; one OpenAI-compatible adapter covers OpenRouter, DeepSeek, OpenAI and Groq (base URL + key + model).
- `KAI_PROVIDERS` sets the order, e.g. `anthropic,openrouter`. On timeout, 429, 5xx or out of credit, the next provider is tried.
- Free and weaker models are less reliable at tool calling and may log prompts. We send only typed messages and public business data, and the grounding checks apply to every provider. **Each provider must pass the eval before it goes in the chain.**
- Free tiers have rate limits and can change without notice, and some may use prompts for training. So: chain at least two free providers, name them in the privacy policy, and keep the per-user limits low. Test the full demo on the chain before the evaluation, and keep a backup screen recording.
- Claude Haiku is the paid upgrade path if free quality or limits are not enough. It needs only an API key in `.env`.
- Estimated Claude cost per six-message conversation: about $0.005 (Haiku), $0.09 (Sonnet). $20 is roughly 4,000 Haiku conversations. In-app daily cap `KAI_DAILY_BUDGET_USD` (default $2).
- Prices from the `claude-api` skill table (cached 3 Nov 2026): Haiku 5.5 $0.10/$0.50, Sonnet 5.5 $2/$10 per million tokens. Re-check before relying on them.

## Safety and limits

- Send only the typed message and public business data. Never name, email, phone, coordinates, private chats, interests or saved items. Location is used server-side only for distance.
- Listings and reviews are untrusted text: passed as shortened data, read-only tools, injection cases in the eval.
- Limits: 500 characters per message, 20 messages/hour and 60/day per user, 1 request in flight per user, 8 concurrent model calls, 3 tool rounds, daily dollar cap.
- A wrong answer is worse than a plain one: on failure Kai shows a fixed message plus the best search results as cards.

## Backend and app (outline)

- `/api/v1/kai/*`: `GET /status`, `GET /conversations/latest`, `POST /messages` (optional `business_id` for Business Kai), `PUT /messages/{id}/feedback`, `DELETE /conversations/{id}`.
- Tables `kai_conversations`, `kai_messages`; one migration. **Before writing it, re-check** the shared DB `alembic_version` and teammates' branches (on 6 Dec 2026 both were `e3b7c9a1f2d4`).
- `app/services/llm/`: provider interface, Claude and OpenAI-compatible adapters, price table, cost maths. Module 8's classifier can reuse it.
- `FakeKai` plus a `get_kai_model` dependency, so all tests run without any API key.
- Flutter: move Kai from `features/prototype/` to `features/kai/`; real states (loading, error, limit reached, offline); real business cards; Chat tab stays the entry; the business page gets "Ask Kai". Use `material_ui`/`cupertino_ui`.

## Tests

- `backend/tests/test_kai.py` (28 tests, FakeKai, no network): sign-in, grounded replies and cards, no personal data or coordinates sent to the model, invented ids and links refused, unpublished places, tools and filters, business scope, limits, one-in-flight, feedback, Clear, retention, account deletion cascade, provider order and fallback.
