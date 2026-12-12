module.exports = (b) => {
  b.chapter("Implementation");
  b.p("This chapter discusses how Khojlo was implemented. It describes the implementation pipeline, the core algorithms in pseudocode, the two AI modules, the security techniques, the external services, the user interface and the deployment. No source code is given; the core logic is documented with pseudocode.");

  // ------------------------------------------------------------------ 4.1
  b.section("Project Methodology");
  b.p("The implementation follows the same pipeline for every module, so that each module is built, tested and integrated in the same way.");
  b.ps(
    "The first stage is the data model. The tables of a module are written as SQLAlchemy models and each schema change is committed as an Alembic migration, so that every environment can be brought to the same schema with one command. The second stage is the service layer: all business rules of the module are written as plain Python functions that do not depend on HTTP, for example the verification checks, the moderation rules, the search engine and the review rating. This keeps the rules testable and lets REST routes, the WebSocket and background jobs share them. The third stage is the API: thin FastAPI routers validate the request with Pydantic schemas, check the user's role, call the service and return a typed response.",
    "The fourth stage is the Flutter feature. Each feature has a data layer (repositories that call the API), Riverpod providers that hold the state, and presentation widgets, which mirrors the layers of [[f:layered]]. The fifth stage is testing: backend tests run against an in-memory database and the Flutter tests render widgets, and both are written together with the module (Chapter 5). The sixth stage is integration. Work is done on branches, merged into the dev branch through pull requests, and merged into the main branch at each evaluation. A sprint review demonstrates the integrated increment to the supervisor.",
    "The two AI modules use the same pipeline but need no model training. The chatbot builds its knowledge from the published business rows that are already in the database, and the recommender computes scores from the user's interests and activity. Their design is described in Section 4.3."
  );
  b.p("[[t:structure]] lists the main source folders of the repository, which follow the layers of the architecture.");
  b.table("structure", "Main source folders of the Khojlo repository", [3000, 6026], ["Folder", "Content"], [
    ["backend/app/api", "FastAPI routers: auth, users, businesses, feed, search, compare, reviews, promotions, chat, notifications, media, geo, admin."],
    ["backend/app/services", "Business rules: verification, moderation rules, search (engine, strategies, ranking), reviews, chat, notifications, push, email, geocoding, routing, media."],
    ["backend/app/models, schemas, core", "SQLAlchemy models, Pydantic schemas, configuration, security and database session."],
    ["backend/alembic, backend/tests", "Database migrations and the automated backend tests."],
    ["frontend/lib/features", "One folder per feature: account, admin, auth, business, chat, discovery, legal, maps, notifications, promotions, reviews, search."],
    ["frontend/lib/core", "Shared code: network, realtime, storage, push, maps, location, media, router, theme and widgets."],
    ["frontend/test", "Automated Flutter widget and unit tests."],
  ], { size: 19 });

  // ------------------------------------------------------------------ 4.2
  b.section("Algorithms");
  b.p("Three algorithms represent the core logic of Khojlo: the ranking of search results, the automatic verification of a business and the rating score. Each is given with its input, output and pseudocode.");
  b.sub3("Search relevance ranking");
  b.p("After the filter strategies have selected the matching businesses, [[a:rank]] orders them. The relevance of a business is the sum of points that each query token earns, by the place where it matches. A whole-query match on the name earns the most. Ties are broken in favour of newer businesses, then nearer ones, then better-rated ones, so that popularity never outranks a better text match.");
  b.algo("rank", "Search relevance ranking", "query q, tokens T of q, filtered businesses B, current time, user location (optional)", "businesses ordered by relevance", [
    [0, "**for each** business b **in** B **do**"],
    [1, "score(b) ← 0"],
    [1, "**if** name(b) equals q **then** score(b) ← score(b) + 100"],
    [1, "**for each** token t **in** T **do**"],
    [2, "**if** a word of name(b) starts with t **then** score(b) ← score(b) + 60"],
    [2, "**else if** t occurs in name(b) **then** score(b) ← score(b) + 40"],
    [2, "**if** t occurs in the category **then** score(b) ← score(b) + 30"],
    [2, "**if** t occurs in a service name **then** score(b) ← score(b) + 20"],
    [2, "**if** t occurs in the tagline **then** score(b) ← score(b) + 15"],
    [2, "**if** t occurs in the address **then** score(b) ← score(b) + 10"],
    [2, "**if** t occurs in the description **then** score(b) ← score(b) + 8"],
    [0, "isNew(b) ← (age of b ≤ 30 days)"],
    [0, "**sort** B by (−score, not isNew, distance, −ratingScore, name)"],
    [0, "**return** B"],
  ]);
  b.sub3("Automatic business verification");
  b.p("[[a:verify]] decides the verification status of a business after anything that is relevant to it has changed, for example the owner's email, the listing, the storefront photo or a report. Only an unverified business moves; a verified business keeps its badge until an administrator revokes it, and the statuses that wait for an administrator or the owner are left alone.");
  b.algo("verify", "Automatic business verification", "business b with its owner", "verification status of b", [
    [0, "**if** b is suspended **or** status(b) ≠ Unverified **then return** status(b)"],
    [0, "emailOK ← owner's email is verified"],
    [0, "profileOK ← category, description (30 characters or more), address, map pin, phone, a photo and opening hours are present"],
    [0, "storefrontOK ← a storefront photo was taken in the app"],
    [0, "recordOK ← no open flag, no open report and no upheld report concern b"],
    [0, "**if** emailOK **and** profileOK **and** storefrontOK **and** recordOK **then**"],
    [1, "status(b) ← Verified; write an audit-log entry; notify the owner"],
    [0, "**else if** emailOK **and** profileOK **and** storefrontOK **then**"],
    [1, "status(b) ← Pending review; write an audit-log entry; notify the owner"],
    [0, "**return** status(b)"],
  ]);
  b.sub3("Count-weighted rating score");
  b.p("Sorting by the plain average rating would put a business with a single five-star review above one with 4.8 stars from 12 reviews. [[a:rating]] therefore ranks by a score that pulls the average towards a prior mean when there are few reviews, as in [[e:score]]. The prior mean is C = 3.5 and its weight is m = 3 reviews; r is the average rating and n the number of reviews.");
  b.eq("score", "S = (m × C + r × n) / (m + n)");
  b.algo("rating", "Count-weighted rating score", "average rating r, review count n, prior mean C = 3.5, prior weight m = 3", "ranking score S", [
    [0, "**if** n ≤ 0 **then return** −1 (unrated businesses come last)"],
    [0, "S ← (m × C + r × n) / (m + n)"],
    [0, "**return** S"],
  ]);
  b.p("For example, one five-star review gives S = (3 × 3.5 + 5 × 1) / 4 = 3.875, while 4.8 stars from 12 reviews gives S = (3 × 3.5 + 4.8 × 12) / 15 = 4.540; the second business ranks first. These two values are reproduced by the unit tests in Section 5.1.2.");

  // ------------------------------------------------------------------ 4.3
  b.section("Training Results and Model Evaluation");
  b.p("Khojlo has two AI modules, the RAG chatbot (Module 7) and the recommender (Module 10). Neither trains a model: the chatbot uses a hosted language model through an API and the recommender is a content-based scoring function. This section therefore describes how each module works, the data it uses and how it is evaluated.");
  b.sub3("RAG chatbot");
  b.ps(
    "The chatbot answers questions such as ‘Which cafe near me is open now?’ or ‘Does this salon offer a discount?’. Its knowledge source is the platform's own database. Only published businesses that are not suspended are used, and only public fields: name, category, tagline, description, address, services and prices, opening hours, active offers and rating. Private data such as messages and email addresses are never retrieved.",
    "The pipeline has four steps. In the retrieval step the question is turned into a PostgreSQL full-text query, combined with structured filters that the question implies (category, price, open now, distance), and the best matching businesses are selected. In the augmentation step their facts are formatted as a short context. In the generation step the question and the context are sent to the Claude API with an instruction to answer only from the context and to cite the businesses used. In the response step the answer is shown with links to those businesses. If the retrieval step finds nothing relevant, the system does not call the model and replies that it has no information, so the chatbot refuses instead of guessing (BR-8). The API key stays on the server."
  );
  b.sub3("Recommender");
  b.ps(
    "The recommender is content-based [6], [7]. For a user u and a business b it computes a score from the match between b and the profile of u: whether the category of b is among the interests that u selected, how often u saved, viewed or searched for businesses of that category or with similar services, and a small bonus for new businesses so that new listings are not buried. The weights of these parts are constants in the configuration. Already saved businesses are excluded, and the top K businesses are shown in the Curated for You row with the reason, for example because you like cafes. A user with no interests and no activity receives the general feed. The scoring needs no training data and works for businesses that have no reviews yet."
  );
  b.sub3("Evaluation method");
  b.p("The chatbot is evaluated with a fixed set of questions in six groups: opening hours, services, prices, offers, location and questions outside the data. A question is correct when the answer agrees with the stored data, and a question outside the data is correct when the chatbot refuses. Response time is measured against PER-4. The recommender is evaluated offline on held-out activity: the saves of each test user are hidden, K recommendations are produced, and Precision@K and Recall@K are computed as in [[e:prec]] and [[e:rec]], where R__K__ is the set of K recommended businesses and L is the set of businesses that the user actually saved.");
  b.eq("prec", "Precision@K = |R__K__ ∩ L| / K");
  b.eq("rec", "Recall@K = |R__K__ ∩ L| / |L|");
  b.p("[[t:aieval]] holds the results of the evaluation run. The values are entered after the final run, so that the table reports measured values only.");
  b.table("aieval", "Evaluation results of the AI modules", [3300, 3300, 2426], ["Module and metric", "Target", "Result"], [
    ["Chatbot: answers that agree with the stored data", "Reported as a percentage of the question set", "To be recorded"],
    ["Chatbot: correct refusals for questions outside the data", "Reported as a percentage of the question set", "To be recorded"],
    ["Chatbot: response time", "5 seconds or less for 90% of questions (PER-4)", "To be recorded"],
    ["Recommender: Precision@K", "Reported for K = 5 and K = 10", "To be recorded"],
    ["Recommender: Recall@K", "Reported for K = 5 and K = 10", "To be recorded"],
  ], { keep: true, size: 19 });

  // ------------------------------------------------------------------ 4.4
  b.section("Security Techniques");
  b.p("This section describes the techniques that protect the accounts, the data and the communication of Khojlo. [[t:security]] lists each threat with the technique that counters it and the automated test that checks it.");
  b.ps(
    "Authentication is handled by Khojlo's own backend. A password is stored only as a bcrypt hash [13], which is slow to compute and salted, so stolen hashes are hard to reverse. After a successful sign-in the backend issues a short-lived JSON Web Token [12] as an access token (30 minutes) and a longer-lived refresh token (14 days). The Google Sign-In alternative sends a Google ID token, which the server verifies before it signs the user in. One-time codes for email verification and password reset expire after 10 minutes and are limited by attempts and by day.",
    "Authorisation is role-based. Every protected route depends on the current user and, for owner and admin functions, on the role; an owner can edit only their own business and a conversation can be read only by its two participants. Suspended and banned accounts are refused at sign-in and on every request. Failed sign-ins are throttled: after five wrong passwords for an email from one address, that email and address are refused for 15 minutes even with the right password, and an address that fails for many different emails is refused as well. Unknown emails are counted like real ones and the error message is the same, so the response does not reveal which accounts exist.",
    "Input validation uses Pydantic schemas, which reject malformed data, short passwords, admin sign-up and ratings outside 1 to 5. The ORM binds parameters, which prevents SQL injection. In production the server refuses to start with a placeholder or short signing key and serves no interactive API documentation. Privacy is protected by asking for consent before use, by never scanning private message text during moderation, by using the device location only for the request it was sent with, and by deleting all of a user's data when the account is deleted. In deployment all traffic uses HTTPS, WSS and TLS."
  );
  b.table("security", "Security techniques and the tests that check them", [2300, 3700, 3026], ["Threat", "Technique", "Automated test"], [
    ["Stolen password data", "bcrypt hashing with a salt", "Unit tests UT-10 to UT-12 (Section 5.1.2)"],
    ["Password guessing", "Throttle: 5 failures lock an email and address for 15 minutes", "test_repeated_failures_lock_the_sign_in; test_correct_password_is_refused_during_a_lockout"],
    ["Account enumeration", "Same message for wrong password and unknown email; unknown emails are counted", "test_unknown_emails_are_counted_like_real_ones"],
    ["Privilege escalation", "Role checks; admin sign-up refused", "test_cannot_register_as_admin; test_only_admins_reach_the_admin_panel"],
    ["Reading another user's chat", "Participant check; admin access only after a report", "test_other_people_cant_see_or_use_a_conversation; test_admins_read_a_conversation_only_once_it_is_reported"],
    ["Hijacked WebSocket", "First message must carry an access token; refresh tokens refused", "test_sockets_must_authenticate_first; test_a_refresh_token_is_not_enough"],
    ["Weak server key", "Production refuses a placeholder or short key and serves no API docs", "test_production_refuses_an_insecure_key; test_production_serves_no_api_docs"],
    ["Banned user keeps access", "Account standing checked on every request", "test_banning_hides_reviews_and_suspends_businesses_and_can_be_lifted"],
  ], { size: 19 });

  // ------------------------------------------------------------------ 4.5
  b.section("External APIs/SDKs");
  b.p("[[t:apis]] lists the third-party APIs and SDKs used in the project, with the purpose of each and the place where it is used.");
  b.table("apis", "Details of the APIs and SDKs used in the project", [1900, 2000, 2200, 2926], ["Name and version", "Description of API", "Purpose of usage", "Where used"], [
    ["Google Sign-In [23] (google_sign_in 7.x; google-auth)", "Identity service of Google", "Sign in with a Google account", "Flutter sign-in screen; verify_google_id_token() in core/security"],
    ["Firebase Cloud Messaging [17] (firebase_messaging 16.x; HTTP API)", "Push notification service", "Deliver notifications to devices", "Flutter push client; FcmSender in services/push"],
    ["SMTP email service [24]", "Outgoing email", "One-time codes for verification and reset", "services/email_service"],
    ["Photon and Nominatim (OpenStreetMap) [19]", "Geocoding services", "Address search and reverse lookup of the map pin", "OsmGeocoder in services/geocoding"],
    ["OpenRouteService [20] (API v2)", "Routing service", "Route and travel time to a business", "OrsRouter in services/routing"],
    ["MapLibre GL [18] (maplibre_gl 0.27.x) with OpenFreeMap tiles", "Vector map renderer and tile server", "Draw the maps in the app", "Flutter core/maps"],
    ["Google Geocoding API [22] (optional)", "Geocoding service of Google", "Alternative geocoder when GEOCODING_PROVIDER is google", "GoogleGeocoder in services/geocoding"],
    ["Claude API (Anthropic) [21]", "Hosted language model", "Generate chatbot answers from retrieved facts", "Chatbot service (Module 7)"],
  ], { size: 19 });

  // ------------------------------------------------------------------ 4.6
  b.section("User Interface");
  b.p("This section presents the user interface of each part of the application and describes the screens. The application has five tabs on a floating bottom bar: Home, Explore, Map, Chat and Business.");
  b.sub3("Customer screens");
  b.p("The sign-in and registration screens ask for email and password or offer Google Sign-In, and registration shows the privacy policy with a consent box that is never pre-ticked. The home screen greets the user, shows the current location, a search bar and category chips, and the rows New This Week, Trending, Nearby and Curated for You. The Explore tab holds the search field with suggestions, the filter and sort controls, the result cards and the Compare button that opens the side-by-side view. The business page shows the photos, the Verified badge, the opening state, buttons to call, get directions or send a message, the offers and the reviews. The Map tab shows the businesses on the map with a nearby carousel and the route preview. [[f:uiRegister]] and [[f:uiSignin]] show registration and sign-in, [[f:uiHome]] the home screen, [[f:uiExplore]] and [[f:uiCompare]] the search and the comparison, [[f:uiBiz]] and [[f:uiReviews]] the business page, and [[f:uiMap]] and [[f:uiRoute]] the map and the route.");
  b.shots([
    { key: "uiRegister", caption: "Registration", file: "ui_register.jpg" },
    { key: "uiSignin", caption: "Sign-in", file: "ui_signin.jpg" },
    { key: "uiHome", caption: "Home and discovery feed", file: "ui_home.jpg" },
    { key: "uiExplore", caption: "Search, filters and results", file: "ui_explore.jpg" },
    { key: "uiCompare", caption: "Comparison of businesses", file: "ui_compare.jpg" },
    { key: "uiBiz", caption: "Business details", file: "ui_business.jpg" },
    { key: "uiReviews", caption: "Services and reviews", file: "ui_reviews.jpg" },
    { key: "uiMap", caption: "Map tab", file: "ui_map.jpg" },
    { key: "uiRoute", caption: "Route preview", file: "ui_route.jpg" },
  ], 3);
  b.sub3("Chat and chatbot screens");
  b.p("The Chat tab lists the conversations with the latest message and the unread count. A conversation shows the messages with seen receipts and typing signals, lets the user attach a photo, and offers Block and Report. The chatbot screen presents the conversation with suggested questions, a text field and a send button, and every answer links to the businesses it used. [[f:uiChatList]] and [[f:uiChat]] show the chat screens, and [[f:uiBot]] and [[f:uiBotPlace]] show the chatbot.");
  b.shots([
    { key: "uiChatList", caption: "Conversation list", file: "ui_chatlist.jpg" },
    { key: "uiChat", caption: "Conversation", file: "ui_chat.jpg" },
    { key: "uiBot", caption: "AI chatbot", file: "ui_kai.jpg" },
    { key: "uiBotPlace", caption: "Chatbot on a business", file: "ui_kaiplace.jpg" },
  ], 4);
  b.sub3("Business owner and administrator screens");
  b.p("In the Business tab an owner registers a business step by step, edits it, manages photos, services, hours, offers and campaigns, and sees analytics. A verification checklist lists the four checks and says what is still missing, and offers the storefront camera. The admin panel opens with an overview of the queues and the activity of the last 14 days, and has pages for referred businesses, reports, flags, users and the audit log. [[f:uiOwner]] shows the owner dashboard, [[f:uiVerify]] the verification checklist, and [[f:uiAdmin]], [[f:uiAdminReports]], [[f:uiAdminFlags]], [[f:uiAdminUsers]], [[f:uiAdminBiz]] and [[f:uiAdminLog]] the admin pages.");
  b.shots([
    { key: "uiOwner", caption: "Owner dashboard and analytics", file: "ui_owner.jpg" },
    { key: "uiVerify", caption: "Verification and storefront photo", file: "ui_verify.jpg" },
    { key: "uiAdmin", caption: "Admin overview", file: "ui_admin_overview.jpg" },
    { key: "uiAdminReports", caption: "Reports queue", file: "ui_admin_reports.jpg" },
    { key: "uiAdminFlags", caption: "Spam and flags", file: "ui_admin_flags.jpg" },
    { key: "uiAdminUsers", caption: "Users", file: "ui_admin_users.jpg" },
    { key: "uiAdminBiz", caption: "Businesses", file: "ui_admin_businesses.jpg" },
    { key: "uiAdminLog", caption: "Activity log", file: "ui_admin_activity.jpg" },
  ], 4);

  // ------------------------------------------------------------------ 4.7
  b.section("Deployment");
  b.p("This section specifies the environment in which Khojlo runs and shows the physical deployment with the UML deployment diagram in [[f:deploy]].");
  b.ps(
    "The application server is a Linux host that runs Python 3 with Uvicorn (ASGI), the FastAPI application, the Alembic migrations and the background jobs. The team uses one of two popular hosting platforms for it, Render (as a web service) or AWS EC2 (as a Linux instance); the choice is made at release and the deployment steps are the same on both ([[t:stack]] lists the software stack). The database is a managed PostgreSQL database on Supabase, reached through its session pooler over TLS. The Android application is built as an APK with Flutter, and the web build is served as static files.",
    "A release has four steps. The environment variables (database URL, signing key, SMTP, Firebase and routing keys, and the language-model key) are set on the host and never committed to the repository. The command alembic upgrade head brings the database schema up to date. Uvicorn starts the application behind HTTPS. The Flutter clients are built with the address of the server."
  );
  b.fig("deploy", "deployment_diagram.png", "Deployment diagram of Khojlo");
  b.table("stack", "Software stack of the deployment", [3000, 6026], ["Part", "Technology"], [
    ["Client", "Flutter [16] 3.41+ and Dart 3.11+; Android 10 or later and current web browsers"],
    ["Application server", "Linux; Python 3 and Uvicorn; FastAPI [14] 0.115+; SQLAlchemy 2; Alembic"],
    ["Database", "PostgreSQL [15] 14+ on Supabase (session pooler)"],
    ["Hosting platform", "Render web service or AWS EC2 instance"],
    ["External services", "Firebase Cloud Messaging, Google Sign-In, SMTP, OpenFreeMap, Photon, Nominatim, OpenRouteService, Claude API"],
  ], { keep: true, size: 19 });
};
