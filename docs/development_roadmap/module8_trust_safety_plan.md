# Module 8 at 100%: Trust and Safety — Plan

Status: **R1 built** (10 Dec 2026): the 13 features for the FYP presentation on **15 Dec 2026**, listed in
[Built: R1](#built-r1-10-dec-2026) at the end. The rest is R2: its plan and what
has been built are in [module8_r2_plan.md](module8_r2_plan.md).

This is Tier 3 of [module8_admin_moderation_plan.md](module8_admin_moderation_plan.md), the 60% record (admin panel,
reports, rule-based flags, enforcement, audit log, automatic verification, Community Guidelines). It settles
document review decision 7 (the Trust Score) and the "New" abuse problem that Module 10 left in `trust_factor()`. It
covers SRS FR-14, FR-15, FR-19, FR-26 to FR-30, BR-13, BR-18 and BR-24, and proposes new requirements (provisional;
see the last section).

## Goal

In the user's words: "make Khojlo known as the place where everything is authentic and no customer gets deceived.
Minimize lies, fraud, fake information, fake reviews, impersonation, scams, false claims, and false or abusive
wording. Think out of the box."

## Core idea: trust controls reach

Most deception only works if people see it, and Khojlo already decides who sees what: Module 10's ranking, the
spotlight for new places (the "New near you" row and the "Something new to try" slots) and the new-business and
offer pushes. So anyone can post, but only trusted content spreads. Each case gets one of three answers:

| Answer | When | Examples |
|---|---|---|
| **Remove** | A clear violation | A scam listing, reviews from a ring, faith hate |
| **Reduce** | Doubtful, and deleting would be risky | Ranked lower, no spotlight, no pushes while an admin looks |
| **Label** | Customers should know | "Visited", "Owner's claim, not checked by Khojlo", "Last confirmed open", "Confirmed by visitors" |

Khojlo's mission makes it extra exposed: a new shop has about 3 reviews, so 3 fake ones can be its whole rating. The
rating, the "New" label and the spotlight need the most protection.

## What the code shows (checked 10 Dec 2026)

The plan was agreed before a full code read. Most of it holds. These points correct it or add to it:

1. **There is no leetspeak normalizer.** `moderation_rules.py` matches its word lists as typed. Its only
   `_normalize` is for mass messaging (lower case, punctuation removed). There are no Urdu-script words in the rules.
   Normalizer v2 starts from zero, but `services/search/text.py` already strips accents (NFKD) and can be reused.
2. **"A flag never hides anything" is BR-18, not BR-13.** BR-13 says reported content stays visible until an admin
   decides. The code comments and the Kai plan cite BR-13 for both. Hiding hate and doxxing (D2) needs an exception
   to both rules. The plan also holds some content *before* it goes public (brand look-alikes, blocked numbers, a
   first offer in a high-risk category), which is an exception to BR-18 too. The SRS change lists all of them in
   one new rule (BR-26).
3. **The push token can't anchor the device log.** At sign-out the app deletes its FCM token
   (`frontend/lib/features/notifications/push_controller.dart`, `deleteToken()`), so the next account on the same
   phone gets a new token, and people who never allow push have none. The device log uses a random install ID (D3).
4. **The "New on Khojlo" push goes out at creation.** `create_business` (`backend/app/api/businesses.py`) notifies
   everyone interested in the category before any check, so a fake brand reaches them at once. It must wait for the
   Verified badge and enough trust.
5. **Deleting a listing wipes its history.** `delete_business` is a hard delete, and deleting an account deletes the
   owner's businesses. Their reviews, reports and flags go too; audit entries stay, pointing at an id that no longer
   exists. This is how a bad rating gets reset. Tombstones hook in here (D4).
6. **The seed would trip the new detectors.** The 12 demo reviewers each review 3 to 8 of the 31 businesses, which
   looks like a ring, and seed review text is built from about 20 shared sentences, which looks like templates. The
   seed needs varied reviews and less overlap first, and "no flags on the honest seed" becomes a pass bar.
7. **The shared DB is one migration behind `dev`.** It is at `c6f2d9a4b7e1`; `dev`'s head is `d2b8f4a6c1e9`
   (Module 10's `user_events`, not applied yet). The prevalence metric needs `user_events`, so run
   `alembic upgrade head` on it before the demo. The new migration chains after `d2b8f4a6c1e9`.
8. **Real moderation data is tiny:** 10 audit entries, 6 flags and 5 reports (171 reviews, 21 users). Admin decisions
   can't measure the rules, so the hand-written red-team set is the measuring stick.
9. **Location rules.** SEC-7 says device location is not stored against the user. A check-in stores no coordinates,
   but "this person was at this shop at this time" is still a location record, so SEC-7 needs a stated exception. On
   the web, `Position.isMocked` is always false and browser location can be faked in developer tools, so the Visited
   badge comes from the Android app only, like the storefront photo.
10. **Smaller facts.** Offers already need the Verified badge (`promotions.py`). Owner replies (58 on the shared DB)
    and user names are never scanned. Nothing blocks throwaway email domains (`email_service.py` only skips dummy
    ones). The displayed rating is a plain average; the count-weighted `ranking_score` (prior 3.5, weight 3) feeds
    only ranking and Module 10's `quality`.

## Decisions

| # | Decision | Answer | Why |
|---|---|---|---|
| D1 | Approach | **Trust controls reach:** remove, reduce, label. Anyone can post; only trusted content spreads. | Most deception needs to be seen, and Khojlo controls what is seen. |
| D2 | Hide faith or sect hate, blasphemy accusations and doxxing while they wait for an admin? | **Yes, hide at once** (user, 10 Dec 2026). Only these classes; the author is told it's under review. | In Pakistan this content can lead to real violence; a few wrongly hidden reviews are the smaller risk. A written exception to BR-18 and BR-13. |
| D3 | Check-ins and a device log? | **Both** (user, 10 Dec 2026). Check-ins from the Android app store only the business and the time. The device log uses a random ID the app makes at install, stored as a keyed hash. | Proof of visit is the strongest signal against fake reviews; the device log links owners to their second accounts. Needs privacy-policy lines and a version bump (only seed users exist, so just bump). |
| D4 | Tombstones? | **All suspended or deleted listings, kept 1 year** (user, 10 Dec 2026): the phone as a keyed hash, the name, an approximate pin, and the rating and strikes. | Stops returning scammers and rating resets. A stated exception to SEC-8, named in the privacy policy. |
| D5 | LLM second opinion | **After 15 Dec** (user, 10 Dec 2026). | The free Groq quota is small and Kai's demo needs it. Rules and the red-team eval come first; the LLM stays only if it beats them. |
| D6 | Detection order | Rules, then patterns, ML last. No model training. AI never removes anything on its own. | No labelled data (10 audit entries). Rules are free and explainable. Same stance as the 60% record. |
| D7 | Identity checks | No CNIC/NADRA checks, no SMS OTP, no fingerprinting SDK. The anchors are check-ins, tombstones, the install ID and the brand registry. | Cost, privacy and time. |
| D8 | Private chats | Never scanned on the server (SEC-5). Safety tips are worked out on the customer's phone. | Keeps Module 9's promise. |
| D9 | Trust scores | Internal only. Customers see the evidence ("Visited", "Confirmed by visitors"), never a number. | A visible number invites gaming and disputes. |
| D10 | Fake reviews on a business | The owner is struck **only on linked evidence** (same device, same phone, an owner-run ring). Otherwise the reviews go and a neutral alert shows. | A competitor could buy fakes to frame a rival. |
| D11 | LLM providers | Free providers only, through Kai's chain (`backend/app/services/llm/`). | CO-12. Replaces the 60% idea of "Claude through the `anthropic` SDK". |

## Threat model

Ranked by harm × likelihood. "Today" is what the 60% build already catches.

| # | Threat | Examples | Harm / likelihood | Today | Main answers |
|---|---|---|---|---|---|
| 1 | Advance-payment fraud | "50% advance on Easypaisa, JazzCash or Raast": caterers, wedding halls, photographers, hotels, custom cakes, bridal tailors | High / High | Partly: one wording rule | Rule packs, number blocklist, first-offer check in high-risk categories, chat safety tip |
| 2 | Brand clones taking orders | A fake "Kababjees" with a new number | High / High | No: only the same phone, or the same name within 200 m | Brand registry with a hold, blocklist |
| 3 | Fake reviews | Friends, WhatsApp review-swap groups, paid reviewers, competitor 1-star floods | Med / High | Partly: 3+ five-star reviews from week-old accounts in 24 hours | Check-ins, weighted rating, review gates, the four pattern detectors |
| 4 | Posing as Khojlo | "Khojlo Support" asking customers for OTPs; "pay Rs 2,000 for the Verified badge" sent to owners | High / Med | No | Reserved names, rule pack, system-only notices, "never charges" lines |
| 5 | Faith or sect hate, blasphemy accusations, doxxing | Boycott calls against a minority-owned shop; staff phone numbers in a review | Extreme / Low; can lead to real violence in Pakistan | Word list only | Rule pack that hides at once (D2); CNIC and phone patterns |
| 6 | Listing hijack; rating reset by re-registering | Delete a 2-star listing and list it again | High / Med | Duplicate rule only | Tombstones, device log; ownership disputes after 15 Dec |
| 7 | Fake "New" and false claims | Old brands as "New"; "Halal certified", "PFA approved", "PTA-approved" phones, replicas sold as originals, "guaranteed cure" | Med / High | No | Opening date and branch fields, "Not actually new?", claim labels, rule packs |
| 8 | Black-magic, quack and fee scams | "amil baba", "kala jadu ka ilaj", "love marriage specialist", visa or job registration fees, often under Other | High / Med | No | Rule pack |
| 9 | Retaliation and extortion | An owner insults or doxxes a reviewer in a reply; a customer says "free meal or 1 star" | Med / Med | No: owner replies aren't scanned | Reply scanning, an extortion report reason |
| 10 | Dead or wrong listings | Closed shop, wrong pin, fake hours, stolen photos | Low / High | Storefront photo only | Visitor answers, "Last confirmed open"; photo reuse after 15 Dec |
| 11 | Abuse that dodges filters | Urdu script, `b h e n`, digits for letters, dropped vowels, invisible characters, `۰۳۰۰` | Multiplies the others / High | Partly | Normalizer v2 |

## Prevention: friction scaled to reach

### Check-ins as proof of visit (must-have)

- The customer taps **"I'm here"** on the business page. It works within about 150 m of the pin, with a location
  accurate to 100 m or better, and rejects mock GPS (geolocator's `Position.isMocked`; Android app only).
- The server checks the distance and throws the coordinates away. It stores only who, which business and when.
- One check-in per business a day, at most 10 a day per person. Two check-ins at shops too far apart to travel
  between in the time don't count (worked out from the shops' pins, not the person's location).
- A review written within 30 days after a check-in gets a **"Visited"** badge.
- After a check-in, one optional tap: was it open, and were the hours, prices and pin right? Answers from distinct
  trusted visitors give **"Confirmed by visitors"** and **"Last confirmed open"**.
- The owner's own check-ins, and those from accounts on the owner's device, don't count.
- Check-ins also feed Module 10 as a strong signal, like a save, but only while the personalised feed is on (SEC-11).
- Rejected: a static QR code at the counter (a photo of it gets shared, and the owner picks who sees it) and a chat
  as proof (anyone can open one).

### A rating fakes can't move (must-have)

- Each review counts by its writer's account trust (0 to 1). A Visited review counts 1.5 times.
- Until a business has 10 points of trusted reviews, the category average fills the gap:
  `rating = (sum of trust × stars + max(0, 10 − total trust) × category average) / max(10, total trust)`.
  After that it is the plain trust-weighted average.
- The card shows the rating and the plain counts ("4.0 ★ · 12 reviews · 7 Visited"). An info sheet explains how the
  rating works.
- It replaces `ranking_score`, which Module 10's `quality` reads, so re-run `python -m evals.recs.run` afterwards and
  keep its three checks passing.

Worked example (demo step 2): a café has 3 reviews from established reviewers (trust 1.0) averaging 3.8, in a
category averaging 4.0. Four new ring accounts (trust 0.2, the starting value for an account with nothing behind it)
each give 5 stars.

| | Plain average | Trust-weighted rating |
|---|---|---|
| Before | 3.80 | 3.94 |
| After the ring | 4.49 | 4.02 |
| Change | +0.69 | +0.08 |

### Reach gates (must-have)

- **Writing a review:** the account is older than 24 hours, at most 5 reviews a day, no throwaway email domain, and a
  pledge to tick (never pre-ticked): "Nobody paid me or gave me a discount for this review."
- **Spotlight, "new" boost, new-business push and offer pushes:** need the Verified badge plus enough business trust.
  BR-24's one-in-four share for new places stays, filled from verified, trusted ones.
- **High-risk categories** (Events & Photography, Hotels & Stays, Clinics & Doctors, Pharmacies, Education &
  Tutoring, Home Services, Electronics & Mobiles; slugs `events`, `hotels`, `healthcare`, `pharmacy`, `education`,
  `home-services`, `electronics`): the first offer goes live only after an admin has looked at it.

### Brand registry (must-have)

- A hand-built list of about 100 Pakistani chains with their official public numbers, taken from the chains' own
  websites. A teammate can build it.
- A new listing whose name looks like a brand (`rapidfuzz`, after normalizing) and whose phone isn't one of that
  brand's numbers is **held for an admin before it's published**. The owner is told why and how long it takes.
- A real branch gets the label **"New branch"**, never the new-business spotlight.

### Honest "New" (must-have)

- New fields: the opening date, and "Is this a branch of an existing brand?"
- "New" means opened within 30 days (`NEW_BUSINESS_DAYS`). Listings without an opening date, including the seed's,
  keep using `created_at`, so Kai's eval doesn't change.
- A one-tap **"Not actually new?"** report.
- A rule flags reviews on a "New" listing that say "for years", "saalon se" or "bachpan se".
- Lying about it earns a false-information strike.
- This settles the long-open "old brands claiming New" problem. It plugs into `trust_factor()` and `fresh()` in
  `backend/app/services/recs/scorer.py`, and into `is_new_business()` in `backend/app/services/business_service.py`,
  which today uses only `created_at`. `is_new_business()` feeds the cards, the feed, search order, Kai's "new"
  filter and campaign order, so one change fixes "New" everywhere.

### Shield owners and customers from fake-Khojlo scams (must-have)

- "Khojlo", "official", "support", "admin" and "verified" are reserved in business names and user names.
- Official notices arrive only as system notifications (the `account` and `verification` kinds), never in chat. The
  Community Guidelines say so.
- The verification screen says "Khojlo never charges for verification." The sign-in code screen says "Khojlo never
  asks you for this code."

### Identity anchors without CNIC (must-have)

- **Tombstones (D4).** When a listing is suspended or deleted, keep for 1 year: its phone as a keyed hash, its name,
  an approximate pin (about 150 m), its rating, review count and strikes, and why it ended. A new listing that
  matches gets no "New" badge, and the admin sees the old record; a match with a suspended listing is held.
- **Device log (D3).** The app makes a random install ID on first launch (kept in `flutter_secure_storage`) and sends
  it at sign-up and sign-in. The server stores it as a keyed hash with the account, never shows it to anyone, and
  deletes it with the account. Clearing the app's data gives a new ID, so the log adds friction; it isn't proof.
  (Today `register_device` moves a push token to the new account, `device.user_id = user.id`, and sign-out deletes
  the token, so the link between accounts is lost.)
- **Why "keyed":** a plain hash of a phone number can be reversed by trying every number, so all three (tombstone
  phones, blocked numbers, install IDs) are hashed with a secret server key.

## Detection: rules, then patterns, ML last

### Normalizer v2 (must-have)

One function turns any text into three views for the rules:

1. **Clean text:** NFKC; zero-width characters, tatweel and Urdu diacritics removed; Arabic and Urdu letter variants
   unified (ي/ی, ك/ک, ه/ہ); `۰-۹` and `٠-٩` turned into `0-9`.
2. **Number view:** digits joined across spaces and dashes, and spelled-out numbers ("zero three hundred", Roman Urdu
   number words) turned into digits. Phone, wallet, IBAN and CNIC patterns read this view. Leetspeak isn't undone
   here, or `0300` would become `o3oo`.
3. **Word view:** leetspeak undone (`0`→o, `1`→i, `3`→e, `4`→a, `5`→s, `@`→a, `$`→s), spaced letters joined
   (`b h e n` → `bhen`), letters repeated 3 or more times collapsed. Then each word is reduced to a **consonant
   skeleton**. Urdu script leaves out short vowels, and Roman Urdu spellings differ mostly in their vowels, so one
   skeleton list covers both scripts and most spellings: "kanjar", "kunjar" and "کنجر" all become `knjr`.

Guarding against false alarms (the "Scunthorpe" problem):
- Skeletons apply only to whole words with 3 or more consonants. Shorter words stay in exact lists, written out in
  both scripts.
- A test checks every skeleton against a list of common honest words. Example of the risk: the insult "harami" and
  "haram" (forbidden, common in food reviews) share the skeleton `hrm`, so "harami" stays in an exact list.
- The false-alarm rate is measured on honest reviews (see the eval).

### New rule packs (must-have)

| Pack | Examples | Where | Action |
|---|---|---|---|
| Black magic, quacks, visa and job fees | "amil baba", "kala jadu ka ilaj", "love marriage specialist", "guaranteed cure", "visa guaranteed", job registration fees | listings, offers, campaigns, Kai notes, reviews | Flag, high in the queue |
| Review bribery | "5 star do discount lo", "review ke badle", "free dessert for a review" | listings, offers, campaigns, Kai notes, reviews | Flag |
| Posing as Khojlo | "Khojlo support", "Khojlo team", "verification fee", "send the OTP", "your account will be blocked" | all public text and names | Flag; reserved names refused |
| "Not new" clues | "for years", "saalon se", "bachpan se", "since 2010" | reviews on a "New" listing | Flag on the business |
| Faith or sect hate, blasphemy accusations, doxxing | Slurs, blasphemy accusations and boycott calls aimed at a faith or sect; a CNIC number (`#####-#######-#`); a phone number about a person ("waiter ka number"); in an owner reply, any number that isn't the business's own | reviews, replies, listings, Kai notes, names | **Hidden at once**, first in the queue (D2) |
| Payment handles in public text | IBANs starting `PK`, Raast IDs, wallet numbers | Reviews: flag. Listings and offers: checked against the blocklist only, because "we accept JazzCash" is a fair Kai note (FR-33) and asking for an advance is already a rule | Flag |

The hate list must never fire on a group's name alone: a review that mentions the church or mosque next door is fine.

### Scan owner replies (must-have)

`PUT /reviews/{id}/reply` (`backend/app/api/reviews.py`) runs the text rules, the doxxing rule and the insult lists,
like a review. Owners keep the right to answer, including "we think this review is fake".

### A scam-number blocklist that learns (must-have)

- Every upheld scam adds its phone, wallet and IBAN numbers to the blocklist, as keyed hashes.
- If one appears again in a listing, offer, campaign, review, Kai note or new sign-up, the content is held for an
  admin. A sign-up is created but can't publish anything until an admin looks.

### Pattern detectors

| Detector | Rule | Build |
|---|---|---|
| Review rings | 3 or more accounts each reviewing the same 3 or more businesses within 14 days, with the same lean (all 4–5★ or all 1–2★, so honest regulars don't look like a ring). Bulk removal in one click. | Must-have |
| Owner-linked reviewers | Same install ID as the owner, same phone, or a 5★ review within an hour of the reviewer's first chat with that business (chat times only, never the text). | Must-have |
| Template reviews | Near-duplicate text (`rapidfuzz`) on different businesses within 30 days. | Must-have, cut first if short |
| Floods | A 1-star surge pauses new reviews from low-trust accounts for 48 hours, with a neutral "We're checking unusual activity on this page" note. | Must-have, cut first if short |
| Photo reuse | The same photo on different listings: a 15-line difference hash written with Pillow (already installed). Not `imagehash`, which pulls in scipy. | After 15 Dec |

### LLM second opinion (after 15 Dec, D5)

Kai's free provider chain gives a second opinion on borderline public content only. It never sees chats (SEC-5),
never removes anything, and is kept only if it beats the rules on the red-team set. A check that the storefront sign
matches the name (the 60% record's idea) could use a free vision model in the same chain later; it isn't planned.

## Community, enforcement, appeals and the queue

### Internal trust scores (must-have)

Shown as evidence, never as a number (D9). The parts and their weights live in one dict, like `scorer.WEIGHTS`, and
are tuned on the red-team and seed data. A new account with nothing behind it starts at 0.2.

- **Account trust:** account age, email or Google sign-in, share of Visited reviews, removed content, accuracy of
  past reports, device links to struck accounts.
- **Business trust:** Verified badge, check-ins from distinct trusted people, share of Visited reviews, upheld
  reports, active strikes, proven claims.
- Business trust replaces today's rule in `trust_factor()` (half the "new" boost while any report is open) and gates
  the spotlight and the pushes. Kai quoting trusted reviews first comes after 15 Dec, because it touches Kai's eval.

### Report weight (must-have)

A report counts by the reporter's track record: 0.5 for a new reporter, up to 1 for one whose reports are usually
upheld. When scam reports add up to 1.5 (about three reporters), the listing's reach is cut while an admin looks,
without removing it. Today one report from a competitor halves a rival's "new" boost (BR-24).

### Enforcement by harm class (must-have)

Strikes expire after 90 days.

| Harm class | First time | Repeat |
|---|---|---|
| Scam, impersonation, faith hate, doxxing | Hide and suspend now | Ban, and blocklist the numbers |
| Owner-linked fake reviews | Remove them, strike, lose the badge and spotlight for 30 days | Suspend the listing |
| Abusive wording | Hide it and warn | 7-day suspension, then 30-day, then a ban |
| Wrong info or false claim | A correction request with a deadline | Force the "Owner's claim" label, and strike |

### Neutral consumer alert (must-have)

Shown for 30 days after fake reviews are removed: "We removed reviews on this page that broke our rules." The owner
is struck only on linked evidence (D10).

### Appeals (must-have)

One per decision, within 7 days, decided by a different admin. A win removes the strike and restores reach. The seed
needs a second admin account.

### Ownership disputes (after 15 Dec)

Proof by storefront photo, a check-in at the shop and the official number; then the listing is transferred.

### Queue order (must-have)

Harm × reach × confidence. Reach is views in the last 24 hours (`business_views`, which counts signed-out visitors
too, plus feed impressions from Module 10's `user_events`). Confidence is each rule's precision on the red-team set.
Bulk actions for rings. A 2-hour target for scams: older items turn red.

### Protect the honest (must-have)

- Reporters stay hidden from owners.
- Reviewers show as first name and initial (already the case: `display_name()`).
- Owners can't start chats (already the case: only customers open conversations).
- A written policy: truthful negative reviews aren't removed on request, even when Pakistan's PECA law is cited for
  defamation. The owner can reply, report or appeal.
- New report reasons: on a listing, "Not actually new" and "Pretending to be another business or Khojlo"; on a
  conversation, "Threatened a bad review unless I gave something".

### Chat safety tip (must-have)

When an incoming message asks for an OTP, an advance or a wallet number, the customer's own phone shows a tip:
"Khojlo never asks for codes. Only pay an advance to a business you trust. You can report this chat." The check runs
in the app and nothing is sent to the server, so SEC-5 holds.

## Metrics and the red-team eval

**Metrics** on the admin Overview, in a new "Trust" card (must-have):

| Metric | Meaning | From |
|---|---|---|
| Prevalence | Share of views that went to content later removed | `business_views`, `user_events`, `moderation_actions` |
| Proactive rate | Share of removals the system caught before any report | flags, reports, actions |
| Exposure before action | Views that removed content got before it was removed | as prevalence |
| Honest-owner friction | Share of honest new listings that got held. Must stay low. | holds and their outcomes |
| Appeal overturn rate | Share of appeals won | appeals |
| Repeat-offender rate | Share of struck accounts struck again within 90 days | strikes |
| Visited share | Share of reviews with the Visited badge | reviews, check-ins |

Reviews have no view count of their own, so a review's exposure is estimated from its business page's views while
it was up.

**Red-team eval** in `backend/evals/moderation/`, modelled on `backend/evals/kai/`: offline, no keys, a few seconds
(`python -m evals.moderation.run`).
- 60 deceptive cases in English, Urdu script and Roman Urdu across the 11 threats, including dodges, and 60 honest
  look-alikes ("advance booking for weddings, pay at the venue", a review mentioning the mosque next door, "saalon
  se" on an old shop that doesn't claim "New").
- It also runs over every seed review and reply as an honest set.
- It reports the catch rate and false-alarm rate, today's rules against the new ones, per threat and overall. This
  is the defense chart.
- Proposed pass bars: at least 85% of deceptive cases caught; at most 5% false alarms on the honest look-alikes; no
  flags on the honest seed.
- Honest caveat for the defense: we wrote the cases. So 20 more from a teammate who hasn't seen the rules are run
  once and reported separately.

**Tests** (pytest and `flutter test`, both suites green, `flutter analyze` at zero): each rule pack in both scripts
and with dodges, the three normalizer views and the skeleton collision check, holds and hides, check-in distance,
mock and travel limits, the rating formula, the detectors on the ring fixture and on the honest seed, strike expiry,
appeals by a different admin, the privacy wording, and in the app the check-in button, labels, alert banner, appeal
button and a safety tip that makes no network call.

## Libraries and datasets

**Use:**
- `rapidfuzz` (MIT) for brand look-alikes and template reviews. It's a new dependency: check that it installs on
  Python 3.14 first.
- Python's own `unicodedata`, and Pillow (already installed) for photo reuse after 15 Dec.
- A public-domain list of throwaway email domains, copied into the repo (check its license first).
- A hand-built brand registry and word lists.
- RUHSOLD (Roman Urdu hate speech, EMNLP 2020), only to test the word lists for catches and false alarms, after
  checking its license.
- Kai's LLM chain, after 15 Dec (D5).

**Skip:**

| Skipped | Why |
|---|---|
| `imagehash` | Pulls in scipy; 15 lines of Pillow do the same job. |
| Detoxify and other transformer models | Gigabytes of dependencies, English-first, weak on Roman Urdu. |
| Perspective API | Sends text to Google; weak on Urdu; needs sign-up and quota. |
| Yelp fake-review datasets | English, US restaurants, different fraud patterns. |
| Training a model | No labelled data. |
| NADRA/CNIC checks, SMS OTP | Cost and privacy; not available to a student project. |
| Fingerprinting SDKs | Privacy and Play Store policy risk; the random install ID is enough. |
| Scanning chats on the server | SEC-5. |
| Shadow-bans | Deceives the user; we tell people what happened (BR-10). |
| AI removing content on its own | An admin decides (D6). |
| Sentiment analysis | A negative review isn't a fake one. |

## For the builders: data and API sketch

One migration, chained after `d2b8f4a6c1e9`. Re-check the shared DB's `alembic_version` and teammates' branches
first. It only adds:

| Table or field | What |
|---|---|
| `businesses.opened_on`, `is_branch`, `brand_id` | Honest "New" and branches |
| `businesses.held_reason`, `alert_until` | Held before publishing; the neutral alert |
| `brands` | Name, aliases, official numbers (public) |
| `check_ins` | Who, which business, when, and the visitor's answers (open, hours, prices, pin) |
| `reviews.pledged_at` | The no-payment pledge |
| `device_links` | Account, install ID (keyed hash), first and last seen |
| `tombstones` | Phone (keyed hash), name key, approximate pin, summary, reason, ended at, expires at |
| `blocked_identifiers` | Kind (phone, wallet, IBAN), keyed hash, the action that added it |
| `strikes` | Account or business, harm class, the action, expires at |
| `appeals` | The action, who, text, status, the deciding admin (not the original one) |
| Enums | Flag labels `impersonation`, `hate`, `doxxing`, `false_claim`; flag target `reply`; the new report reasons |

Trust scores are worked out on the fly at first, which is cheap at our size; cache them later if needed.

New calls: `POST /businesses/{id}/check-in`, `PUT /check-ins/{id}/answers`, `POST /appeals`, `GET /admin/appeals`,
`POST /admin/appeals/{id}/decide`, `GET /admin/rings`, `POST /admin/rings/{id}/remove`, `GET /admin/trust-metrics`.
The install ID travels in a header (`X-Install-Id`) at sign-up and sign-in.

New setting: the secret key for the keyed hashes (for example `TRUST_HASH_KEY`), with a placeholder in
`backend/.env.example` and a line in `docs/team_setup.md` in the same change.

## Build order (2 to 3 days)

Start of day 1: re-check the shared DB's `alembic_version` and teammates' branches, and apply Module 10's migration to
the shared DB.

| Day | Item | Build |
|---|---|---|
| 1 | Normalizer v2 and the new rule packs, in both scripts | Must-have |
| 1 | Owner-reply scanning; scam-number blocklist | Must-have |
| 1 | Review gates (account age, 5 a day, throwaway domains, pledge); reserved names | Must-have |
| 1 | Opening date and branch fields; honest "New" in `is_new_business()`, `fresh()` and `trust_factor()` | Must-have |
| 1 | Brand registry with the hold; the new-business push waits for the badge | Must-have |
| 1 | Tombstones; device log with the install ID | Must-have |
| 2 | Check-ins, Visited badge, visitor answers | Must-have |
| 2 | Trust-weighted rating and its info sheet; re-run the recs eval | Must-have |
| 2 | Trust scores into `trust_factor()`, the spotlight and pushes; report weight; first-offer check in high-risk categories | Must-have |
| 2 | Seed fix (varied reviews, less overlap); ring and owner-link detectors with bulk removal | Must-have |
| 2 | Template and flood detectors | Must-have, cut first if short |
| 2 | Enforcement by harm class with strikes; appeals; neutral alert; queue order | Must-have |
| 3 | Red-team eval; metrics on the Overview | Must-have |
| 3 | App: check-in button, "New" and branch fields, claim labels, rating info sheet, appeal button, alert banner, chat safety tip | Must-have |
| 3 | Demo seed (fake brand, ring accounts, second admin, Urdu-script review); SRS v1.6, SDD notes, privacy-policy lines and version bump; a "Built" section here | Must-have |
| After 15 Dec | Photo reuse; LLM second opinion; ownership-dispute screen; Kai quotes trusted reviews first | After 15 Dec |

This is tight for 3 days. **Cut first if short:** the template detector, the flood pause, visitor answers
("Confirmed by visitors"), the honest-owner friction metric, the appeal screen (keep the API). **Never cut:**
normalizer v2 and the rule packs, the brand hold and the push gate, ring detection with bulk removal and the weighted
rating, the chat safety tip, the red-team eval, the privacy-policy lines, and the tests.

## Demo story (2 minutes)

1. A fake "Kababjees Express" asking for an Easypaisa advance is held at publish: the name looks like a brand in the
   registry and the phone isn't one of the brand's. Nobody got a "New on Khojlo" push.
2. Four ring accounts give a café 5 stars. They're flagged as a ring, the rating moves by 0.08 instead of 0.69, one
   click removes all four, and the neutral alert appears.
3. A review with Urdu-script abuse and spaced-out letters is caught.
4. A "send advance on JazzCash" chat message shows a safety tip on the customer's phone, and the server never read
   the chat.
5. The Overview shows the catch rate (today's rules against the new ones) and prevalence.

## Proposed SRS, SDD and privacy-policy changes (provisional)

**IDs checked 10 Dec 2026 (read-only):** the editable SRS goes up to FR-34, BR-24, SEC-11, CO-12 and UC-18. The
shared DB is at `c6f2d9a4b7e1`, behind `dev`'s `d2b8f4a6c1e9`. The only teammate branch ahead of `dev` is
`origin/temp` (thesis and diagram files; no SRS or migration change). So **FR-35, BR-25, SEC-12 and UC-19 onwards
look free.** Re-check before writing them into the SRS, and keep existing numbers stable.

**New (v1.6):**
- **FR-35 Proof of visit:** check in at a business from the app within about 150 m; a review within 30 days after a
  check-in shows "Visited"; visitors may confirm it was open and the hours, prices and pin.
- **FR-36 Trust-weighted rating and labels:** each review weighted by account trust and visits, filled with the
  category average until 10 points of trusted reviews, explained in an info sheet; labels "Visited", "Confirmed by
  visitors", "Last confirmed open", "Owner's claim, not checked by Khojlo" and "New branch".
- **FR-37 Honest "New", branches and impersonation:** opening date and branch question; "New" means opened within 30
  days; a "Not actually new?" report; a brand registry holds look-alike listings for an admin; reserved words in
  names.
- **FR-38 Appeals:** one appeal per decision, within 7 days, decided by a different admin; a win removes the strike
  and restores reach.
- **FR-39 Chat safety tips** (section 4.7): the app shows a tip when an incoming message asks for a code, an advance
  or a wallet number; the check runs on the device.
- **BR-25 Trust controls reach:** the spotlight, the "new" boost and the new-business and offer pushes need the
  Verified badge and enough trust; scam reports adding up to 1.5 (by the reporters' track records) cut a listing's
  reach while an admin looks.
- **BR-26 Holds and hides** (the exceptions to BR-13 and BR-18): held before publishing: a brand look-alike, a
  blocked number, the first offer in a high-risk category. Hidden at once until an admin decides: faith or sect hate,
  blasphemy accusations, doxxing. Every other flag only flags.
- **BR-27 Strikes:** by harm class, expiring after 90 days; an owner is struck for fake reviews only on linked
  evidence.
- **BR-28 Review gates:** account older than 24 hours, 5 reviews a day, no throwaway email domains, the no-payment
  pledge.
- **BR-29 Honest reviews stay:** a truthful negative review isn't removed on request, defamation claims included; the
  owner can reply, report or appeal.
- **SEC-12 Check-ins and device links:** a check-in stores the business and the time, never coordinates; the install
  ID is stored as a keyed hash, used only against fraud, never shown to owners, and deleted with the account.
- **SEC-13 Fraud records after deletion:** for 1 year after a listing is suspended or deleted, its phone (keyed
  hash), name, approximate pin and rating and strikes; numbers from upheld scams kept as keyed hashes. The privacy
  policy says so.
- **UC-19 Appeal a Decision** and **UC-20 Check In at a Business.**

**Changed (v1.6):** FR-14 (held listings; reach needs the badge), FR-19 (new report reasons, report weight), FR-26
(strikes by harm class), FR-27 (normalizer, patterns, reply scanning, blocklist), BR-13 and BR-18 (point to BR-26),
BR-24 (the "new" boost follows business trust instead of "halved while reports are open"), SEC-7 (see SEC-12), SEC-8
(see SEC-13), UC-16 (bulk actions, appeals), UC-18 (trust metrics), Appendix A (the Module 8 row), the revision
history, and the header, which still says Version 1.4.

**SDD** (the SDD PDF is no longer in the repo, so list the wording in `docs/requirements/document_review.md` when built): data
dictionary rows for CheckIn, Brand, Tombstone, DeviceLink, BlockedIdentifier, Strike, Appeal and the new Business
fields; classes TrustService, TextNormalizer and PatternDetectors; Algorithm 10 revised with harm classes and strikes;
a new algorithm for the trust-weighted rating; a "Held" state before "Listed" in the business lifecycle.

**Privacy policy:** bump `PRIVACY_POLICY_VERSION` (`backend/app/core/privacy.py`) and `kPrivacyPolicyVersion`
(`frontend/lib/features/legal/privacy_policy.dart`) together. Only seed users exist, so just bump. New lines:
- Check-ins: your location is used only when you tap "I'm here", to check you're at the shop. We keep that you
  visited and when, never where you were.
- Device link: the app makes a random ID when it's installed. We keep it scrambled to spot one person running many
  accounts. Businesses never see it.
- Fraud records: when a listing is suspended or deleted, we keep its phone number (scrambled), name, rough location
  and rating summary for 1 year, so it can't come back under a new name. Payment numbers from proven scams are kept
  (scrambled) to block them.
- Reports: how often your past reports were upheld changes how much new ones count.
- Chat safety tips are worked out on your phone; your messages aren't sent to us for this.

**Community Guidelines additions:** pretending to be Khojlo or another business; paid or rewarded reviews; honest
"New" and claims; doxxing; faith hate; extortion ("free meal or 1 star"); the honest-reviews policy; how to appeal.

## Open points and honest limits

- Rooted phones can fake GPS, a modified app can lie about `isMocked`, and clearing app data gives a new install ID.
  These add friction, not proof.
- The brand registry covers about 100 chains. Smaller brands rely on the duplicate rule and reports.
- A new shop's early rating is pulled toward its category average, good or bad, until trusted reviews arrive.
  Visited reviews get it there faster. Trust gates can also slow honest newcomers: watch the honest-owner friction
  metric. BR-24's exploration slots still give them a fair share.
- Skeleton lists will raise some false alarms. The eval measures them, and only the D2 classes hide anything on
  their own.
- The red-team cases are ours, like Module 10's simulated users. The blind teammate set is the honest check.
- The faith-hate list is sensitive to build: slurs, accusations and boycott calls, never a group's name on its own.

## Built: R1 (10 Dec 2026)

| # | Feature | Where |
|---|---|---|
| 1 | A listing named like a well-known brand is held for an admin | `services/brands.py`, `hold_service.py` |
| 2 | Only verified, trusted businesses get the spotlight and pushes; the "New on Khojlo" push waits for that | `trust_service.reach()`, `announce()`, `recs/scorer.trust_factor()` |
| 12 | Urdu script, Urdu digits, look-alike letters and spaced-out words are read | `text_normalize.py` |
| 13 | New word rules: advance payment, paid reviews, posing as Khojlo, black magic, false cures, visa and job fees, counterfeits, threats | `moderation_rules.py` |
| 14 | Faith hate and leaked personal details are hidden at once, and the writer is told | `hold_service.py` |
| 15 | Owner replies are checked too | `moderation_rules.check_reply` |
| 16 | Fake-reviewer groups: an admin removes all their reviews in one click | `ring_service.py`, `/admin/rings` |
| 23 | Hidden trust scores for accounts and businesses | `trust_service.py` |
| 24 | Trust-weighted rating, with a "How it works" sheet | `review_service.weighted_rating()` |
| 28 | "We removed reviews on this page": neutral, for 30 days | `businesses.alert_until` |
| 29 | Chat safety tip, worked out on the phone | `frontend/lib/features/chat/safety_tip.dart` |
| 35 | Red-team test, 60% rules against the new ones | `evals/moderation/` |
| 36 | Trust numbers on the admin Overview | `trust_metrics.py`, `/admin/trust-metrics` |

**Migration:** `e7c3a9f4b1d8`, after `d2b8f4a6c1e9`. Once it's applied, run `python -m app.jobs.rating_refresh` so old
ratings use the new formula, then daily (a reviewer's trust grows with time). No new `.env` keys.

**Different from the plan:**
- `brands.py` has no phone numbers yet, because nobody has checked them on the brands' own sites. So a real branch is
  held too, and an admin lets it through. To let one through automatically, add its official number to `phones`.
- Rings are worked out when the admin opens the list, not stored, so nothing can go stale.
- The "Community Guidelines" lines for "honest New" and appeals wait for R2, which builds those.

**Red-team results** (`python -m evals.moderation.run`, saved in `evals/moderation/last_run.json`):

| Test texts | 60% rules | New rules | Honest texts flagged |
|---|---|---|---|
| Written with the rules (60 bad) | 10% | 100% | 0% |
| Second set, used to improve the rules (24 bad) | 4% | 92% | 0% |
| **Fresh wordings, never tuned to (14 bad)** | **14%** | **36%** | **0%** |

**Quote 36%, not 100%.** The first two sets only show that the rules do what they were written to do. On wordings
they've never seen, word rules catch about a third, which is why the plan also has trust scores, rings, reports and
admins. The fresh set is small and written by us; `BLIND` in `cases.py` is for teammates' own cases, still empty. Don't
tune the rules to either.

**Ratings:** in the demo, four ring accounts give CarePoint Pharmacy 5★. A plain average would go from 4.25 to 4.50; the
trust-weighted one goes from 4.34 to 4.38.

**Recommendations eval** (`python -m evals.recs.run`): its three checks still pass with the new reach rule.

**Demo data** (seed): the ring (`ring.*@khojlo.app`), the held "Kababjees Express" (`brand.demo@khojlo.app`), and an
Urdu review that leaks a phone number. The reviewers' accounts are now 200 days old, so their reviews carry weight. A
database that was already seeded gets these on the next `python -m app.db.seed`.

**Tests:** `tests/test_trust.py` (24), `tests/test_trust_rules.py` (11) and `frontend/test/trust_test.dart` (11).
