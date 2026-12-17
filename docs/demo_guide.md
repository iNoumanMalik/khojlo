# Khojlo demo guide

How to show each part of Khojlo on the seeded demo data. Set up the backend and the app first
([README](../README.md#getting-started)), then run `python -m app.db.seed`. For a demo, use a local
copy of the database (`python -m app.jobs.local_db`, steps in [team_setup.md](team_setup.md)), never
the shared one.

## Accounts

Seeded logins (password `password123`): `owner@khojlo.app`, `customer@khojlo.app`,
`admin@khojlo.app`, the Module 10 personas `maryam@khojlo.app` (likes cafés and bakeries) and
`danish@khojlo.app` (likes tailors and clothing), plus demo reviewers such as
`ayesha.khan@khojlo.app` (Module 5).

## The whole journey in five minutes

Register a **business owner** → complete the registration stepper → the business appears in the
Discovery feed → register a **customer** → save it → see it in Saved/Profile → open Business
Detail → **Message** it (the owner sees it live in the Chat tab) → tab through Explore / Map / Chat /
Business and the prototype screens.

## Feature by feature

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
