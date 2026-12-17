# Fixes from our own testing (17 Dec 2026)

Branch `fix/user-reported-bugs`, after the 100% evaluation.

| What we saw | What changed |
| --- | --- |
| "Typing" was easy to miss in a chat | A typing bubble with three moving dots under the last message, also in an empty chat (`TypingBubble` in `conversation_screen.dart`). The header still says "typing…". |
| No pop-up while the app is open | When the person has the app open (an open live socket), a notification arrives as a `notification.new` event and shows as an in-app banner instead of a push (`PushJob.live`, `session_services.dart`). Chat messages keep their own handling. |
| A banned or suspended person could keep using the app | The server sends `account.blocked` and closes the socket with code 4403; any API call that gets a 403 with `X-Account-Status: blocked` does the same. The app signs out and shows why, with the moderator's note. |
| The heart on a business opened from a promotion banner didn't fill | Saving refreshes the cached business page. |
| Warnings and reports showed the Community Guidelines instead of the case | Every moderation notice stores its case (`notifications.details`, migration `c8a3f5d1e2b7`): what it was about, what it said, the reason, the moderator's note, what happens now and a link. It opens on a new screen at `/notices/{id}` (`GET /notifications/{id}`). Reporters see the outcome but not the note. |
| The admin's note never reached the person | It's in the notice and in the sign-out message, and the admin forms now say "they see it". |
| Tapping "Your account is active again" showed a red error screen | Tab routes (`/home`, `/explore`, `/map`, `/chat`, `/business`) are opened with `go`, never `push` (`openAppRoute`). |

Kai feedback (a question, not a bug): thumbs up or down is stored in `kai_messages.feedback` but
nothing reads it yet. An admin card for it is in [the launch plan](../launch_plan.md).

## Tests

- Backend: `tests/test_notices.py` (10).
- App: `test/user_reported_bugs_test.dart` (9).
