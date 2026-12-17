# Hardening after the evaluation (17 Dec 2026)

Branch `fix/bugs-and-gaps`: items from the private testing notes, fixed and tested.

| Area | What changed |
| --- | --- |
| Trending | Counts people, not page loads: a signed-in person once a day per place, signed-out visits at most `ANON_VIEWS_PER_DAY` (10) a day per place, and never the owner (`business_service.view_points`, used by the feed score and `trending_digest`). The owner's own chart still counts every view. |
| Suspended or held places | No new messages in their chats, they can't be saved, and they leave everyone's saved lists. |
| Passwords | Tokens carry a stamp of the password (`security.password_stamp`), so a new password signs out every other device and a reset link works once. Everyone signs in again once after this ships. |
| Forgot password | Answers the same whether or not the address has an account, also while a code is cooling down. |
| Kai | A price range such as "Rs 1,200–2,500" is no longer mistaken for a phone number. |
| Search | A word matches at the start of a word: "vet" finds "veterinary", not "duvet". |
| Wording | Onboarding, interests and the filter sheet describe what the app does today; the API title no longer says "60% evaluation build". |
| API docs | The Authorize button in `/docs` signs in through `/auth/login/form`. |
| Moderation | A `name_calling` rule for insults in Roman Urdu, Urdu and English, without flagging honest complaints ("bakwas", "rude staff"). Fresh-set score unchanged at 36%. |
| Maps | Pin lookup falls back to Photon when Nominatim is busy. |
| Database | Pool size from settings: `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT` (in `.env.example` and `team_setup.md`). |
| Services | Owners can change their services and prices after registering: Business › Services & prices (`PUT /businesses/{id}/services`, names moderated like the rest of the listing). |

## Tests

- Backend: `tests/test_bugs_and_gaps.py` (26).
- App: `test/edit_services_test.dart` (1).
