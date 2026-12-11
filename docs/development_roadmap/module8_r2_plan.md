# Module 8, R2: the rest of trust and safety — Plan

Status: **stages 1 and 2 built 11 Dec 2026** ([stage 1](#built-stage-1-11-dec-2026), [stage 2](#built-stage-2-11-dec-2026)); stages 3 and 4 not yet. Branch: `feature/module8-trust-safety-r2`.

R1 (13 features) is built; see [module8_trust_safety_plan.md](module8_trust_safety_plan.md), which also holds the
decisions (D1 to D11), the threat model and the reasons behind each feature. This file says how the **19 R2 features**
get built. Where the two differ, this file wins: it was checked against R1's code.

## Before anything: protect the 15 December demo

1. **`dev` stays as it is until R2 is tested.** Decided 11 Dec: build stages 1 and 2 first, test them on 13 Dec, and
   merge before the presentation only if everything passes. Otherwise it waits until after 15 Dec. 14 Dec is for
   rehearsing: no new code. To rehearse, switch to `dev`.
2. **R2 gets its own database, `khojlo_r2`.** (Deleted on 11 Dec, after stages 1 and 2 were merged; make it
   again this way for stages 3 and 4.) `backend/.env` points at `khojlo_ai`, the demo database, so a plain
   `alembic upgrade head` on this branch would change it. Every R2 command sets `DATABASE_URL` itself:

   ```bash
   createdb -h localhost khojlo_r2 && pg_dump -h localhost khojlo_ai | psql -q -h localhost khojlo_r2 > /dev/null
   DATABASE_URL=postgresql+psycopg2://localhost:5432/khojlo_r2 alembic upgrade head
   ```
3. **The shared database in Singapore isn't migrated until R2 is merged.** If it were ahead of `dev`, the demo copy
   (`app.jobs.local_db`) would refuse to run.

## The four stages

Each stage works on its own, ends with both test suites passing, and gets its own commit.

| Stage | Features | Size |
|---|---|---|
| 1. Real visits, honest reviews | 6 review limits · 8 check-in and "Visited" · 9 visitors confirm details | 1 day |
| 2. Honest listings | 3 honest "New" · 4 reserved names · 5 "Khojlo never asks" lines · 10 remember deleted listings · 25 report weight and reasons · 26 "Owner's claim" labels | 1 day |
| 3. Catch cheats | 7 first-offer check · 11 accounts on one phone · 17 scam numbers · 18 owners reviewing themselves · 19 copy-paste reviews · 20 review pause | 1 day |
| 4. Fair consequences | 30 strikes · 31 appeals · 32 queue order · 33 honest bad reviews stay | 1½ days |
| Finish | Docs, SRS v1.7, privacy policy, red-team cases, demo data, PR | ½ day |

About 5 working days in all.

**Cut first if short:** 20, 9, 26, 7. **Never cut:** 8, 3, 6, 31, and the tests. Strikes (30) don't ship without
appeals (31).

## What reading the code changed

1. **"New" lives in five places, not one.** `is_new_business()` covers cards, rows, Kai and search, but
   `recs/scorer.fresh()`, `recs/reasons.py` (twice), the Home headline (`api/feed.py`) and search's "newest" sort read
   `created_at` themselves.
2. **An opening date alone can be abused:** an owner could set it to today and be "New" again. So the date can only
   take "New" away, never give it.
3. **Banned people can't appeal from the app**, because `account_block()` refuses their sign-in. They need a way in
   from the sign-in screen.
4. **The phone check would accuse our own demo.** Signing in to the owner, customer and admin on one laptop links
   them all. Demo accounts (`@khojlo.app`) are left out.
5. **The 24-hour rule would block a live demo** ("sign up, then write a review"). It's a setting, so it can be 0.
6. **Blocking a scam's numbers can be turned against a rival**, by putting the rival's number in a fake listing. The
   admin ticks which numbers to block.
7. **"Support" and "admin" are fine in business names** ("Tech Support Centre"). Only people's names refuse them.
8. **R1 already does the "three reports cut reach" rule:** each open report takes off 0.15 × the reporter's trust. So
   feature 25 only needs the reporter's track record.
9. **No seed rewrite is needed.** The copy-paste check looks at new and edited reviews only, and the seed's shared
   sentences never pass through it.
10. **No `rapidfuzz`.** R1 used Python's `difflib`, and that's enough here too.
11. **Tests on SQLite miss PostgreSQL crashes** (one broke adding an offer, fixed 11 Dec). Stage 1 starts by letting
    the suite run on PostgreSQL as well.

## Stage 1: real visits, honest reviews

**Set-up.** `tests/conftest.py` takes an optional `TEST_DATABASE_URL` (local PostgreSQL, an empty throwaway database);
without it, SQLite as now. Run both before the PR.

**8. "I'm here" check-in** (`check_ins`: who, which business, when)
- `POST /businesses/{id}/check-in` takes latitude, longitude, accuracy and whether the location is mocked. It accepts
  within 150 m of the pin with accuracy of 100 m or better. **The coordinates are used and thrown away** (SEC-12).
- Refused, with a reason people can act on: too far, too vague, mocked, own business, no pin, already today, ten today,
  or too far from the last check-in for the time passed.
- A review written within 30 days after a check-in shows **"Visited"**, and counts 1.5 times in the rating. The page
  shows the count ("12 reviews · 7 visited").
- App: `LocationFix` gains accuracy and `isMocked`. Android only; hidden elsewhere, since a browser's location can be
  faked.
- Module 10: a check-in counts like a save, only while the personalised feed is on (SEC-11). It joins `load_signals`'
  existing query, so Home's query cap still holds. Re-run `evals.recs.run`.

**9. Visitors confirm details.** After a check-in, one optional question: "Was everything on the page right?" Yes, or tap
what's wrong (hours, prices, location, closed for good). Two trusted visitors in 60 days give "Confirmed by visitors"
and "Last confirmed open". An owner's edit to one of those starts its count again. "Closed for good" twice flags the
listing.

**6. Review limits**
- `REVIEW_MIN_ACCOUNT_HOURS` (24) and `REVIEW_DAILY_LIMIT` (5). Editing a review isn't limited.
- Throwaway email domains are refused at sign-up (a short list written by hand, `app/core/throwaway_emails.py`).
- A box to tick, never pre-ticked: "Nobody paid me or gave me a discount for this review." Saved as `pledged_at`.

## Stage 2: honest listings

**3. Honest "New"**
- `businesses.opened_on` and `is_branch`, asked in the registration steps and the edit screen. Both optional, so old
  listings behave as today.
- One helper, used in all five places: **New = joined Khojlo within 30 days, and if an opening date is given it's within
  30 days too, and it isn't a branch, and "New" wasn't taken away.** Every condition can only remove "New".
- A branch shows "New branch". An admin can take "New" away (`new_revoked_at`).
- Reviews on a "New" listing that say "for years", "saalon se" or "bachpan se" raise a flag.

**4. Reserved names.** "Khojlo" in any name; "official" and "verified" in business names; "official", "verified",
"support" and "admin" in people's names. Checked after `text_normalize`, so "Kh0jlo" counts. A Google sign-up with such a
name gets "Khojlo user" instead of an error. Admin accounts are exempt.

**5. Scam warnings.** The verification screen says "Khojlo never charges for verification", the code screen says
"Khojlo never asks you for this code", and the Guidelines say official notices never come by chat.

**10. Remember deleted listings** (`tombstones`, 1 year)
- Written when a listing is deleted (by its owner, or with the account) or suspended: the phone as a keyed hash, name,
  rough pin (about 100 m), rating, review count, reason.
- A new listing matches on the phone, or on a similar name within 200 m. Match with a **suspended** one: held for an
  admin (added to `HOLD_RULES`). Match with a **deleted** one: not "New", and the admin sees the old rating.
- Reinstating removes the record. A daily job removes expired ones.

**25. Reports**
- Weight = the reporter's trust × their record (0.5 to start, up to 1.0 if usually upheld, down to 0.25 if usually not).
- New reasons: on a listing, "Not actually new" (shown only on "New" ones) and "Pretending to be another business or
  Khojlo"; on a conversation, "Threatened a bad review".

**26. "Owner's claim, not checked by Khojlo".** A small line on the business page when its text says things like "halal
certified", "PFA approved", "PTA approved" or "100% original". Worked out when the page opens; nothing is stored.

## Stage 3: catch cheats

Everything here **flags for an admin**. Nothing is removed automatically, apart from the holds listed in BR-26.

**11. Accounts on one phone** (`device_links`). The app makes a random ID on first launch (`flutter_secure_storage`) and
sends it as `X-Install-Id` at sign-up and sign-in. Stored as a keyed hash, shown to nobody, deleted with the account.
Families share phones, so on its own this never flags anyone.

**18. Owners reviewing themselves.** Flags a 4–5★ review when the writer shares the owner's install ID or phone number. A
5★ review within an hour of their first chat is added as a detail, never enough alone (chat times only, SEC-5).

**19. Copy-paste reviews.** A new or edited review of 40 letters or more that's at least 90% the same as another in the
last 30 days, on a different business.

**17. Scam numbers** (`blocked_identifiers`). When an admin upholds a scam they tick which of the listing's phone, wallet
or IBAN numbers to block. A listing with one is held; an offer or campaign is switched off; a review is flagged.

**7. First-offer check.** In `events`, `hotels`, `healthcare`, `pharmacy`, `education`, `home-services` and
`electronics`, a business's first offer waits for an admin. The owner sees "Khojlo is checking this offer".

**20. Review pause.** Five or more 1–2★ reviews in 24 hours from accounts with trust under 0.4 pause reviews from such
accounts on that page for 48 hours, with a neutral note. Everyone else can still review, so a real problem still shows.

**Key for the hashes:** `TRUST_HASH_KEY`, optional, using `SECRET_KEY` when empty. It must be the same for everyone on the
shared database, so it goes in `.env.example` and `docs/team_setup.md`.

## Stage 4: fair consequences

**30. Strikes** (`strikes`, expire after 90 days). The admin still decides; the app **suggests** the penalty and the
admin can change it.

| Harm | First time | Again |
|---|---|---|
| Scam, impersonation, faith hate, leaked details | Suspend | Ban |
| Fake reviews linked to the owner | Remove, strike, no spotlight for 30 days | Suspend the listing |
| Abusive wording | Hide and warn | 7 days, then 30, then a ban |
| Wrong info or a false claim | Ask for a correction | Strike |

An owner is struck for fake reviews only on linked evidence (D10).

**31. Appeals** (`appeals`)
- A new screen, Account › Decisions, lists what was decided about your content and account, each with **Appeal**. The
  notices link there.
- One appeal per decision, within 7 days, decided by **a different admin** (the server checks). A win undoes the
  decision and its strike; either way the person is told why.
- Suspended and banned people: the sign-in refusal offers "Appeal", which checks their password (or Google) without
  signing them in, under the same sign-in limits.
- A second seed admin, `admin2@khojlo.app`.

**32. Queue order.** Most harmful first: harm of the label × how many people saw it in 24 hours × how reliable the rule
is. Scams waiting more than 2 hours turn red.

**33. Honest bad reviews stay.** A Guidelines section: a truthful bad review isn't removed on request, defamation claims
included. The owner can reply, report or appeal.

## Data

Migrations start after `e7c3a9f4b1d8`, one per stage, and only add. Check the shared database and teammates' branches
first.

| Stage | Adds |
|---|---|
| 1 (built) | `check_ins`; `reviews.visited`, `reviews.pledged_at` |
| 2 (built) | `businesses.opened_on`, `is_branch`, `new_revoked_at`; `tombstones` |
| 1 and 2, loopholes (built) | `tombstones.reports`, `report_reason`, `owner_id`; `businesses.visits_latitude`, `visits_longitude`; `users.inbox` |
| 3 | `device_links`; `blocked_identifiers`; `offers.held_at`; `businesses.reviews_paused_until` |
| 4 | `strikes`; `appeals`; `businesses.reach_blocked_until` |

## Docs to change with the code

- **SRS v1.7:** FR-35 (proof of visit), FR-38 (appeals), BR-27 (strikes), BR-28 (review limits), BR-29 (honest reviews
  stay), SEC-12, SEC-13, UC-19, UC-20; FR-37 and BR-26 widened; SEC-7 and SEC-8 point to the new rules. The wording is in
  the first plan's last section.
- **Privacy policy:** check-ins, the install ID, records of deleted listings, report history. Bump both versions.
- **Guidelines, SDD notes, `CLAUDE.md`, `.env.example`, `team_setup.md`**, and a "Built" section here.

## Tests

- Both suites on every stage, plus the backend suite on PostgreSQL before the PR.
- `evals.recs.run` after stages 1 and 2; `evals.moderation.run` after stages 2 and 3. **Quote the fresh set's number**
  and never tune rules to `FRESH` or `BLIND`. Don't run Kai's eval near the demo.
- Must be covered: check-in distances and refusals, that no coordinates reach the database, the five "New" places, each
  tombstone path, demo accounts never linked, a different admin for appeals, undoing each kind of decision, and Home's
  query cap.

## Showing it (evaluation, 15 Jan 2027)

1. Check in at the venue, using a demo shop pinned there that morning: the review gets "Visited".
2. Delete a 2★ listing and add it again: no "New", and the admin sees the old rating.
3. Review your own shop from the owner's phone: flagged.
4. Remove a review, appeal it, and win with the second admin: it comes back.

## Needed from people

| Who | What |
|---|---|
| A teammate | 20 made-up scam or fake texts for the `BLIND` set, written without seeing the rules |
| A teammate | Official phone numbers for the brands in `backend/app/services/brands.py`, from the brands' own sites |
| You | An Android phone for check-ins |

## Built: stage 1 (11 Dec 2026)

| Feature | Where |
|---|---|
| Check-in (8) | `app/models/check_in.py`, `app/services/check_in_service.py`, `app/api/check_ins.py`; app: `frontend/lib/features/visits/` |
| "Visited" reviews (8) | `reviews.visited`; 1.5 times in `review_service.refresh_rating`; badge in `review_card.dart`, count in `rating_summary.dart` |
| Visitors confirm details (9) | `check_in_service.answer`, `visitor_view`, `forget_answers`; a notice on the business page; the `visitors_closed` flag |
| Review limits (6) | `review_service.must_wait`, `app/core/throwaway_emails.py`, the tick box in `review_sheets.dart` |
| Tests on PostgreSQL | `TEST_DATABASE_URL` in `tests/conftest.py` (a local database whose name ends in `_test`) |

- **Migration:** `f1b6d3e8a2c7`, after `e7c3a9f4b1d8`. It only adds.
- **API:** `POST /businesses/{id}/check-in`, `PUT /check-ins/{id}/answers`. Older copies of the app can't post a review
  until they're updated, because the tick box is required.
- **Trust needed to confirm a detail:** 0.4, about a week-old account with a verified email.
- **Travel check:** two check-ins further apart than 2 km plus 120 km/h for the time between them are refused, measured
  between the shops' own pins.
- **Limit of the idea:** a changed copy of the app can send any position. A check-in makes a false visit harder, not
  impossible, which is why it counts 1.5 times and not more.
- **Demo data:** the seed adds check-ins at Brew & Bloom, The Reading Room and Forno Italiano.
- **In a live demo,** set `REVIEW_MIN_ACCOUNT_HOURS=0` to sign up and review at once. The "I'm here" button shows in
  the Android app only, never in the browser.
- **Daily job:** `app.jobs.activity_purge` now deletes old check-ins too.
- **Tests:** `backend/tests/test_check_ins.py`, `frontend/test/visits_test.dart`.

## Built: stage 2 (11 Dec 2026)

| Feature | Where |
|---|---|
| Honest "New" (3) | `business_service.is_new_business`, `is_new_branch`, used by cards, Home's boost and headline, "Why am I seeing this?" and search's newest order; app: `OpeningFields` in `business_form_fields.dart` |
| Reviews that say it's old (3) | `moderation_rules.LONG_AGO`, the `not_new` flag on the listing |
| Reserved names (4) | `app/services/reserved_names.py`, checked in `api/auth.py`, `api/users.py`, `api/businesses.py` |
| Scam warnings (5) | `core/widgets/scam_warning.dart` on the verification and code screens; two Guidelines sections |
| Remembering removed listings (10) | `app/models/tombstone.py`, `app/services/tombstone_service.py`, the `removed_before` (held) and `listed_before` (not New) flags |
| Reports (25) | `trust_service.standings`; new reasons; the admin's queue puts reliable reports first |
| Unchecked claims (26) | `app/services/owner_claims.py`; a line on the business page |

- **Migration:** `a2d5f8c1e6b4`, after `f1b6d3e8a2c7`. It only adds.
- **API:** `POST /admin/businesses/{id}/new` takes "New" away or gives it back. A report of "Not actually new", and the
  two flags about it, take "New" away when upheld; they never suspend the business.
- **New key:** `TRUST_HASH_KEY`, optional. Changing it (or `SECRET_KEY`, when it's empty) makes old phone records stop
  matching.
- **Doesn't count:** a listing deleted within 24 hours with no reviews (someone fixing a mistake;
  unless it was held, suspended or not New), and listings that
  were already there when another one was removed (an owner's other branches).
- **A review saying "for years" costs nothing by itself:** the badge, the trust score and the reach stay until an admin
  decides. Otherwise a rival could write one.
- **Limits:** a cheat with a new account, phone number, name and pin isn't matched. Records are only made from now on.
- **Daily job:** `app.jobs.activity_purge` now deletes expired records too.
- **Tests:** `backend/tests/test_honest_listings.py`, `frontend/test/honest_listings_test.dart`.

## Loopholes closed (11 Dec 2026)

Found by reading stages 1 and 2 as a cheat would, then trying each one. `backend/tests/test_loopholes.py` has a test for
every one.

| # | The cheat | What happens now |
|---|---|---|
| 1 | Keep a bad listing and add a second copy | The copy isn't "New" and is flagged (`own_copy`). A similar name somewhere else shows "New branch" |
| 2 | Type "Verified" as the category, or put ✅ in the name | Refused (`reserved_names.category_problem`) |
| 3 | Delete a reported listing before an admin decides | Not "New" when it's added again, and the admin sees how many reports were waiting (`reported_before`) |
| 4 | Spell a blocked name differently: "Khójlo", "KhaadiOfficial" | Refused: accents, look-alike letters and joined words are undone |
| 5 | Come back after a suspension with a new phone, "Cafe" on the name, no pin, or a spare listing | Held: names are compared more loosely, and anything the owner of a suspended listing adds is held. Their older look-alike listings are flagged (`twin_listing`), not held, since they may be honest branches |
| 6 | Give an old opening date, then take it back | "New" stays off until an admin decides (`date_changed`) |
| 7 | Move the pin to a friend's house, let them check in, move it back | Moving it over 300 m in all drops the check-ins and the "Visited" marks (`check_in_service.pin_moved`) |
| 8 | Report a rival as "Not actually new" from many accounts | Those reports no longer lower its trust or reach |
| 9 | Open many accounts | A review needs a verified email, and one mailbox can have one account (`app/core/inbox.py`) |

- **Migration:** `b4e7a1d9c3f2`, after `a2d5f8c1e6b4`. It only adds.
- **New keys:** `REVIEW_NEEDS_VERIFIED_EMAIL`, `ONE_ACCOUNT_PER_MAILBOX`. Both `true`.
- **Demo accounts:** the seed now marks `customer@khojlo.app`, `maryam@khojlo.app` and `danish@khojlo.app` as verified, or
  they couldn't write a review (`@khojlo.app` gets no mail). **Run `python -m app.db.seed` after the merge.**
- **The code box:** `pinput` went from 6 to 7. The old one crashed in debug builds since the app moved to `material_ui`,
  so nobody could type an email code in `flutter run`. Run `flutter pub get` after the merge.
- **A shop that really moves** over 300 m loses its "Visited" marks. That's the price of number 7.
- **Left open:** unchecked-claim labels miss some wordings and Kai isn't told about them; a rival could put someone's
  phone number on a fake listing, so that person's own listing is held until an admin looks.

## Full test of stages 1 and 2 (11 Dec 2026)

On copies of the demo database, in the Android emulator, with email and pushes off.

- **Upgrade:** `alembic upgrade head` on a copy of `khojlo_ai` changed no row counts, and `downgrade e7c3a9f4b1d8` works.
  `dev`'s code also runs on the upgraded database.
- **Old features:** `dev` and R2 gave the same status and fields for 345 reads. Map, chat, offers, saving, feed, the
  Business tab, the admin panel and deleting an account were tried in the app.
- **Automatic tests:** 773 passed on SQLite; on PostgreSQL 769 passed, plus the 5 known `test_kai_eval.py` errors; 237 in
  the app.
- **Fixed:** a wrong email code showed no message (`email_verification_sheet.dart`). Not from R2: `/businesses/mine` had
  no order, so after an edit the Business tab could open another of the owner's shops.
- **Tests and `.env`:** `tests/conftest.py` now sets `ONE_ACCOUNT_PER_MAILBOX`; `false` in a `.env` failed five tests.
- **Left open:** a suspended shop re-added by another account with a new phone *and* two changes to its name ("Naya
  Dhabba" as "Naya Dhaba Cafe") isn't held.
- **Not tried:** a real phone outdoors, Google sign-in, real emails and pushes, Kai.
