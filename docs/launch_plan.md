# Khojlo launch plan

Khojlo passed its final-year evaluation in December 2026. This plan takes it from a working demo
to an app real people use. Each stage ends with something we can ship; tick items off as they land.

## Stage 1: ready to host (first)

- [ ] **Automatic checks on every pull request.** A GitHub Actions workflow that runs `pytest`,
      `flutter analyze` and `flutter test`, so `main` always passes.
- [ ] **A production server with HTTPS.** The API on a managed host, a production database kept
      apart from the team's development one, and daily backups with one restore tried.
- [ ] **Photos on object storage.** Move photos from PostgreSQL to S3-compatible storage behind a
      CDN, so the database stays small and images load fast.
- [ ] **More than one API process.** Move live-chat presence and the rate limits to Redis, so the
      API can run several workers and restart without losing them.
- [ ] **A scheduler for the daily jobs** (`rating_refresh`, `kai_purge`, `activity_purge`,
      `trending_digest`).
- [ ] **Error reports and uptime alerts** (for example Sentry's free tier and an uptime monitor).
- [ ] **Email from our own domain** through a transactional email service, with SPF, DKIM and
      DMARC set, so sign-up codes don't land in spam.

## Stage 2: ready for the stores

- [ ] **Google Play:** app signing, the Data safety form, the account-deletion link, and a closed
      test with enough testers for long enough (check Play's current rule for new developer
      accounts before planning dates).
- [ ] **App Store:** an Apple developer account, the privacy labels, and Sign in with Apple next to
      Google sign-in (Apple's review rules ask for a privacy-friendly sign-in option when an app
      offers a social one).
- [ ] **A public website** with the privacy policy, terms, a contact address and a page for owners.
- [ ] **A licence decision** for this repository.

## Stage 3: trust and safety, the rest

Planned in [module8_r2_plan.md](development_roadmap/module8_r2_plan.md):

- [ ] Stage 3: catching people who cheat ratings, check-ins and reports.
- [ ] Stage 4: strikes that add up, and appeals that a person reviews.
- [ ] An admin card that shows how Kai's answers are rated. People already rate answers with
      thumbs up or down, but nobody reads the ratings yet: the card would list the worst-rated
      answers so we can fix them.

## Stage 4: growth

- [ ] **Owner onboarding in the field:** claim an existing listing, a QR poster for the shop
      window that opens the listing, and a WhatsApp share card.
- [ ] **Public web pages for each business**, rendered on the server so search engines and
      WhatsApp previews can read them.
- [ ] **Urdu in the app.** The interface in Urdu (right to left); Kai stays English-first for now.
- [ ] **Better search** with PostgreSQL full-text and trigram indexes once listings grow past a few
      thousand.
- [ ] **More cities**, one at a time, starting where we can sign up owners in person.

## Stage 5: earning money, fairly

The core stays free for owners. Ideas to test, each clearly labelled in the app:

- **Promoted** places in search and the feed, always marked as promoted and never ahead of the fair
  share new places get.
- **Khojlo Pro** for owners: deeper analytics, more campaigns, and scheduled offers.

## How we'll know it works

| Measure | What it tells us |
| --- | --- |
| Owners who finish a listing and get verified each week | Whether owners find it worth their time |
| People who come back within 7 days | Whether the feed is useful |
| Saves, chats and directions per visit to a listing | Whether discovery leads to real visits |
| Share of reports handled within a day | Whether the community stays safe |
