module.exports = (b) => {
  b.chapter("Testing and Evaluation");
  b.p("This chapter describes how Khojlo was tested and what the tests showed. It covers the test approach, unit, functional, business-rule, integration and device tests, and the automated test suites. Every result in the Actual and Result columns was obtained by running the test on the code base on 5 December 2026; results that have not been recorded yet are marked To be recorded.");

  // ------------------------------------------------------------------ 5.1
  b.section("Manual Testing");
  b.p("Manual testing here means test cases that are written down with their input and expected result and then executed and checked against the actual result. The cases were run through the application programming interface of the backend, against an in-memory test database, so that each run starts from a clean state.");

  b.sub3("Test approach and environment");
  b.ps(
    "Four levels of testing are used. Unit testing checks single functions such as the ranking score, the moderation rules and password hashing. Functional testing checks one requirement at a time through the API, including the error cases. Business-rule testing uses decision tables to check that every combination of conditions in a rule gives the right outcome. Integration testing checks that several modules work together, for example a review that changes a rating and notifies the owner. Tests that need a physical phone, such as the camera, the map and push notifications, are listed as device test cases.",
    "The tests ran on Windows 11 with Python 3.10.11, pytest, SQLAlchemy and an in-memory SQLite database, and with Flutter's test runner for the application. Test users, businesses and reviews are created by the tests themselves, so that no real data is used."
  );

  // ---- unit tests
  b.sub3("Unit Testing");
  b.p("[[t:unit]] lists the unit tests. Each row gives the function, the input and the expected result, and the actual result is the value that the function returned when it was run.");
  b.table("unit", "Unit test cases and results", [800, 2100, 2326, 1500, 1500, 800], ["ID", "Function and purpose", "Input", "Expected", "Actual", "Result"], [
    ["UT-1", "ranking_score: one very good review must not outrank many", "rating 5.0, 1 review", "3.875", "3.875", "Pass"],
    ["UT-2", "ranking_score: many good reviews", "rating 4.8, 12 reviews", "4.540", "4.54", "Pass"],
    ["UT-3", "ranking_score: unrated business", "rating 0, 0 reviews", "−1 (ranks last)", "−1.0", "Pass"],
    ["UT-4", "ranking_score: few reviews", "rating 4.0, 10 reviews", "3.885", "3.885", "Pass"],
    ["UT-5", "scan_text: harmless review", "“Loved the chai, great service!”", "No flag", "No flag", "Pass"],
    ["UT-6", "scan_text: advance payment request", "“Pay 50% advance via JazzCash to confirm your order”", "advance_payment", "advance_payment", "Pass"],
    ["UT-7", "scan_text: phone number in a review", "“Call me on 0300 1234567 for a discount”, as a review", "phone_in_review", "phone_in_review", "Pass"],
    ["UT-8", "scan_text: the same text outside a review", "The same text, not a review", "No flag", "No flag", "Pass"],
    ["UT-9", "scan_text: prize scam", "“Congratulations, you have won a lucky draw! Call now to claim”", "prize_scam", "prize_scam", "Pass"],
    ["UT-10", "bcrypt: hash format", "Hash of “Secret123”", "Prefix $2b$, 60 characters", "Prefix $2b$, 60 characters", "Pass"],
    ["UT-11", "bcrypt: verify the right and the wrong password", "“Secret123” and “secret123”", "True and False", "True and False", "Pass"],
    ["UT-12", "bcrypt: no stored hash", "Password with a missing hash", "False", "False", "Pass"],
  ], { size: 18 });
  b.p("A further unit test checks that the sentence “The biryani was great, 10/10” in a review raises no flag, so the percent-like pattern does not fire on a normal score.");

  // ---- functional tests
  b.sub3("Functional Testing");
  b.p("[[t:func]] lists the functional test cases. Each case sends a real request to the API of the test application and compares the status code and the message with the expected values. The cases cover registration, sign-in, the throttle, role checks, reviews, search, the feed and chat.");
  b.table("func", "Functional test cases and results", [700, 1700, 2000, 1700, 1926, 1000], ["ID", "Requirement", "Input", "Expected", "Actual", "Result"], [
    ["F1", "FR-1 Register", "New email and a valid password", "201 Created", "201 Created", "Pass"],
    ["F2", "FR-1, BR-1 Duplicate email", "Register with an email already used", "409 Conflict", "409: “Email already registered”", "Pass"],
    ["F3", "FR-1 Weak password", "Password shorter than 8 characters", "422 Rejected", "422: minimum 8 characters", "Pass"],
    ["F4", "FR-1 Admin sign-up", "Register with role admin", "422 Rejected", "422: “Admin accounts can't be created through sign-up”", "Pass"],
    ["F5", "FR-2 Sign in", "Correct email and password", "200 and tokens", "200 OK", "Pass"],
    ["F6", "FR-2, BR-2 Wrong password", "Correct email, wrong password", "401", "401: “Incorrect email or password”", "Pass"],
    ["F7", "SEC-9 Unknown email", "Email that has no account", "401, same message as F6", "401: “Incorrect email or password”", "Pass"],
    ["F8", "SEC-9 Lockout", "Five wrong passwords, then the correct one", "429", "429: “Too many failed sign-in attempts. Try again in 15 minutes.”", "Pass"],
    ["F9", "FR-8, SEC-2 Role check", "A customer creates a business", "403", "403: “Business owner account required”", "Pass"],
    ["F10", "FR-8 Create business", "An owner creates a business", "201 Created", "201 Created", "Pass"],
    ["F11", "FR-6 Own review", "The owner reviews their own business", "403", "403: “You can't review your own business. You can reply to reviews instead.”", "Pass"],
    ["F12", "FR-6 Rating range", "Rating 6", "422 Rejected", "422 Rejected", "Pass"],
    ["F13", "FR-6 Review", "Rating 5 with a comment", "201 Created", "201 Created", "Pass"],
    ["F14", "FR-6, BR-4 One review", "A second review of the same business", "409 Conflict", "409: “You've already reviewed Brew & Bloom. Edit your review instead.”", "Pass"],
    ["F15", "FR-6 Authentication", "Review request without a token", "401", "401: “Not authenticated”", "Pass"],
    ["F16", "FR-3 Search", "Search for the keyword coffee", "200 and results", "200 OK", "Pass"],
    ["F17", "FR-11 Feed", "Open the home feed", "200 and rows", "200 OK", "Pass"],
    ["F18", "FR-23 Chat", "A customer opens a conversation with a business", "200 OK", "200 OK", "Pass"],
    ["F18b", "FR-23 Chat", "The customer sends a message", "201 Created", "201 Created", "Pass"],
    ["F19", "FR-23 Own business", "The owner messages their own business", "403", "403: “This is your business. Customers' messages appear in your Chat tab.”", "Pass"],
    ["F20", "SEC-3 Admin panel", "A customer opens the admin overview", "403", "403: “Admin account required”", "Pass"],
  ], { size: 18 });

  // ---- decision tables
  b.sub3("Business Rule Testing with Decision Tables");
  b.p("Two rules of Khojlo depend on several conditions at once, so they are tested with decision tables: the automatic verification of a business and the submission of a review. In each table a column is one rule, a Y means that the condition holds and a dash means that it does not matter.");
  b.p("[[t:dtverify]] is the decision table for automatic verification. A business is verified only when all four checks pass; when the first three pass and only the record check fails, it is referred to an administrator; and when any of the first three fails, it stays unverified and the owner is told what is missing.");
  b.table("dtverify", "Decision table of the automatic verification rule", [2900, 1200, 1200, 1200, 1200, 1326], ["Condition or action", "R1", "R2", "R3", "R4", "R5"], [
    ["Owner's email is verified", "Y", "Y", "N", "Y", "Y"],
    ["Profile is complete", "Y", "Y", "–", "N", "Y"],
    ["Storefront photo is taken in the app", "Y", "Y", "–", "–", "N"],
    ["Record is clean (no open flag or report)", "Y", "N", "–", "–", "–"],
    ["Status becomes Verified", "X", "", "", "", ""],
    ["Status becomes Pending review", "", "X", "", "", ""],
    ["Status stays Unverified and the checklist lists what is missing", "", "", "X", "X", "X"],
  ], { keep: true, size: 19 });
  b.p("[[t:dtreview]] is the decision table for the submission of a review. A review is stored only when the user is signed in, the business is published, the user is not its owner, the user has no earlier review of it and the rating is from 1 to 5.");
  b.table("dtreview", "Decision table of the review submission rule", [3200, 1000, 1000, 1000, 1000, 1000, 826], ["Condition or action", "R1", "R2", "R3", "R4", "R5", "R6"], [
    ["User is signed in", "Y", "N", "Y", "Y", "Y", "Y"],
    ["Business is published", "Y", "–", "N", "Y", "Y", "Y"],
    ["User is not the owner", "Y", "–", "–", "N", "Y", "Y"],
    ["User has no earlier review of it", "Y", "–", "–", "–", "N", "Y"],
    ["Rating is from 1 to 5", "Y", "–", "–", "–", "–", "N"],
    ["Review is stored and the rating is updated", "X", "", "", "", "", ""],
    ["Request is refused (401, 404, 403, 409 or 422)", "", "X", "X", "X", "X", "X"],
  ], { keep: true, size: 19 });
  b.p("[[t:dtmap]] maps each rule to the automated test that covers it. All the tests in the table passed in the run of 5 December 2026.");
  b.table("dtmap", "Decision table rules and the automated tests that cover them", [1300, 4700, 1926, 1100], ["Rule", "Automated test", "Test file", "Result"], [
    ["Verify R1", "test_a_complete_business_is_verified_automatically", "test_verification.py", "Pass"],
    ["Verify R2", "test_an_open_report_refers_the_business_to_an_admin", "test_verification.py", "Pass"],
    ["Verify R3 (email)", "test_verifying_the_email_last_also_verifies", "test_verification.py", "Pass"],
    ["Verify R4 (profile)", "test_checks_say_what_is_missing", "test_verification.py", "Pass"],
    ["Verify R5 (storefront)", "test_a_complete_business_is_verified_automatically", "test_verification.py", "Pass"],
    ["Review R1", "test_submitting_a_review_stores_it_and_updates_the_rating", "test_reviews.py", "Pass"],
    ["Review R2, R3", "test_reviewing_needs_an_account_and_a_published_business", "test_reviews.py", "Pass"],
    ["Review R4", "test_owners_cannot_review_their_own_business", "test_reviews.py", "Pass"],
    ["Review R5", "test_br4_one_review_per_business_per_user", "test_reviews.py", "Pass"],
    ["Review R6", "test_invalid_reviews_are_rejected", "test_reviews.py", "Pass"],
  ], { size: 18 });

  // ---- integration
  b.sub3("Integration Testing");
  b.p("Integration tests check that modules work together. [[t:integ]] lists the scenarios, the modules involved and the automated test that exercises each one.");
  b.table("integ", "Integration test scenarios and results", [700, 2700, 2000, 2526, 1100], ["ID", "Scenario", "Modules", "Automated test", "Result"], [
    ["IT-1", "A customer reviews a business; the review is stored, the rating changes and the owner is notified", "Reviews, Business, Notifications", "test_submitting_a_review_stores_it_and_updates_the_rating; test_owner_is_notified_about_a_new_review", "Pass"],
    ["IT-2", "A customer messages an offline owner; the message is stored and a push is sent", "Chat, Realtime, Push", "test_message_is_pushed_to_an_offline_recipient", "Pass"],
    ["IT-3", "An online owner receives the message live and gets no push", "Chat, Realtime", "test_owner_receives_a_new_message_live_and_gets_no_push", "Pass"],
    ["IT-4", "An open report fails the record check and refers the business to an administrator", "Reports, Verification, Admin", "test_an_open_report_refers_the_business_to_an_admin", "Pass"],
    ["IT-5", "A saved-by user hears about a new offer", "Promotions, Saved, Notifications", "test_people_who_saved_a_business_hear_about_its_new_offers", "Pass"],
    ["IT-6", "A banned user's reviews disappear from ratings and businesses are suspended", "Admin, Reviews, Business", "test_banning_hides_reviews_and_suspends_businesses_and_can_be_lifted", "Pass"],
    ["IT-7", "Changing the business name removes the storefront photo and clears the badge", "Business, Verification", "test_changing_the_name_needs_a_new_storefront_photo", "Pass"],
  ], { size: 18 });

  // ---- device cases
  b.sub3("Device Test Cases");
  b.p("[[t:device]] lists the test cases that need a physical Android phone. The expected results are fixed. Case D-3 was run on the device and its screen is shown in [[f:uiRoute]]; the actual results and verdicts of the other cases are entered when they are run.");
  b.table("device", "Device test cases", [700, 2300, 2900, 1300, 1826], ["ID", "Feature", "Steps and expected result", "Actual", "Result"], [
    ["D-1", "Sign in with Google", "Tap Continue with Google and choose an account; the home screen opens.", "To be recorded", "To be recorded"],
    ["D-2", "Location permission", "Allow location; Nearby shows businesses sorted by distance.", "To be recorded", "To be recorded"],
    ["D-3", "Map and route", "Open Map, tap a pin and Directions; the route and the time show.", "Route to Brew & Bloom drawn on the map; Car 17 min, 14 km, with a Walk option and Start in Google Maps", "Pass"],
    ["D-4", "Storefront camera", "Open the verification checklist and take the storefront photo; the check turns green.", "To be recorded", "To be recorded"],
    ["D-5", "Push notification", "Send a message from another account while the app is closed; a notification arrives and opens the chat.", "To be recorded", "To be recorded"],
    ["D-6", "Photo message", "Attach a photo in a conversation; it appears for both users.", "To be recorded", "To be recorded"],
    ["D-7", "Offline behaviour", "Turn the network off and open a screen; a clear message is shown and no crash happens.", "To be recorded", "To be recorded"],
  ], { size: 18 });

  // ------------------------------------------------------------------ 5.2
  b.section("Automated Testing Tools");
  b.p("The backend and the Flutter application each have an automated test suite that is run before every merge. [[t:testtools]] lists the tools and the result of the latest full run.");
  b.table("testtools", "Automated testing tools and results of the latest run", [2000, 2600, 2900, 1526], ["Tool", "Used for", "Scope", "Result"], [
    ["pytest with FastAPI TestClient", "Backend unit, functional and integration tests", "25 test files; in-memory SQLite database; Python 3.10.11", "341 passed in about 257 seconds"],
    ["flutter test", "Widget and unit tests of the application", "20 test files", "148 passed"],
  ], { keep: true, size: 19 });
  b.p("[[t:perfile]] shows how the 341 backend tests are spread over the test files, which follow the modules of the system.");
  b.table("perfile", "Number of automated backend tests per test file", [3100, 1000, 3100, 1000], ["Test file", "Tests", "Test file", "Tests"], [
    ["test_admin", "23", "test_privacy", "8"],
    ["test_become_owner", "4", "test_promotions", "24"],
    ["test_business_price_hours", "11", "test_push_sender", "7"],
    ["test_categories_contact_profile", "9", "test_realtime", "9"],
    ["test_chat", "21", "test_reviews", "22"],
    ["test_compare", "9", "test_routes", "8"],
    ["test_email_and_password_flows", "6", "test_schema_check", "3"],
    ["test_flows", "12", "test_search", "34"],
    ["test_hours", "7", "test_search_history", "8"],
    ["test_maps", "23", "test_security_hardening", "21"],
    ["test_moderation_rules", "26", "test_seed", "7"],
    ["test_notifications", "12", "test_verification", "8"],
    ["test_photos", "19", "Total", "341"],
  ], { keep: true, size: 19 });
  b.p("The search tests include a performance check that a combined search returns within 3 seconds on a larger set of generated test businesses. These counts are from the run of 5 December 2026.");
  b.sub3("Response times");
  b.p("The response times of search and of live chat delivery were measured on the development machine (Windows 11, Python 3.10.11) with the same test client and the in-memory database as the automated tests. Search was run against 500 generated businesses, 30 times per query, and chat delivery was timed from the moment a customer sends a message until the owner's open WebSocket receives it, 40 times. [[t:timing]] gives the median, the 95th percentile and the maximum. Network delay and the phone are not included, so the figures are the processing time of the server.");
  b.table("timing", "Measured response times of search and chat delivery", [3900, 1000, 1400, 1300, 1426], ["Operation", "Runs", "Median (ms)", "95th pct. (ms)", "Maximum (ms)"], [
    ["Keyword search (q = coffee)", "30", "56", "117", "118"],
    ["Combined search (keywords, open now, 10 km radius, sorted by distance)", "30", "59", "121", "126"],
    ["Filters only (rating 3.5 or more, open now, sorted by rating)", "30", "190", "204", "212"],
    ["Chat message: send to live delivery", "40", "16", "18", "42"],
  ], { keep: true, size: 19 });
  b.p("All search operations stay far below the 3-second target of PER-2, and a chat message reaches the receiver's open connection in well under the 2-second target of PER-6.");

  // ------------------------------------------------------------------ 5.3
  b.section("Evaluation Summary");
  b.p("This section relates the test results to the objectives of the project. The behaviour of accounts, businesses, search, reviews, offers, chat, notifications, verification, moderation and administration is covered by 341 passing backend tests and 148 passing application tests, and the 20 functional cases in [[t:func]] all gave the expected result. The measured response times in [[t:timing]] are within the targets. The remaining device test cases in [[t:device]] and the evaluation of the AI modules in [[t:aieval]] are entered after they have been run, so that only measured results are reported.");
};
