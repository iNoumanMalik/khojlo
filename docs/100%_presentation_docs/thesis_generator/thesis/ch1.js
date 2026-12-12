module.exports = (b) => {
  b.chapter("Introduction and Problem Definition");
  b.p("This chapter introduces Khojlo, a mobile and web platform for discovering local businesses, and defines the problem that the project solves. It states the vision, background, objectives, scope and modules of the system, reviews the existing platforms and research that relate to it, lists the tools and technologies used, and explains the development methodology that was followed.");

  b.section("Overview of the Project");
  b.ps(
    "Khojlo is a cross-platform application, built with Flutter for the frontend and FastAPI (Python) for the backend, that helps people find newly opened, affordable and unique businesses in their own area. Most existing discovery platforms rank businesses by popularity and review volume, which keeps established businesses on top and leaves new businesses almost invisible. Khojlo reverses this emphasis: it gives new and value-driven businesses a dedicated discovery feed and lets customers compare businesses on price, services and value.",
    "The system serves three kinds of users. Customers search, filter, compare, review, save and message businesses, receive personalised recommendations, and can ask an AI chatbot about listed businesses. Business owners register and manage their business profiles, publish offers and promotional campaigns, answer customer messages, and see basic analytics. Administrators review the businesses that the automatic checks refer to them and moderate reviews, chats and listings, so that the information shown to customers stays trustworthy. Maps, addresses and routes are provided through OpenStreetMap data (MapLibre, Photon/Nominatim and OpenRouteService), and the chatbot answers from the platform's own business data using Retrieval-Augmented Generation (RAG).",
    "The project follows the Object-Oriented methodology and the Scrum framework of Agile development. Data are stored in a PostgreSQL database, client–server communication uses RESTful APIs, and a WebSocket connection carries live chat. This report is organised in eight chapters: Chapter 1 defines the problem, Chapter 2 presents the requirement analysis, Chapter 3 the design and architecture, Chapter 4 the implementation, Chapter 5 the testing and evaluation, Chapter 6 the conclusion and future work, Chapter 7 the references, and Chapter 8 the plagiarism report."
  );

  b.section("Vision Statement");
  b.p("The vision statement in [[t:vision]] follows the keyword template of Wiegers and Beatty [1].");
  b.table("vision", "Vision statement of Khojlo", [1700, 7326], null, [
    ["For", "customers who want to find good-value local businesses, and small business owners who need visibility without an advertising budget,"],
    ["Who", "cannot see new or lesser-known businesses on popularity-ranked platforms and must compare listings by hand,"],
    ["The", "Khojlo"],
    ["Is", "a mobile and web business discovery platform"],
    ["That", "shows newly opened and trending businesses in a dedicated feed, lets users search, filter and compare them, and verifies listings automatically so that the information can be trusted,"],
    ["Unlike", "Google Maps, Yelp and Facebook pages, which rank by popularity, review volume or paid reach,"],
    ["Our product", "gives every new, verified business a fair chance to be seen and gives customers one place to compare price, services and offers."],
  ], { boldFirst: true, fillFirst: true });

  b.section("Project Background");
  b.p("This section explains the idea behind Khojlo and the technical concepts on which the system relies.");
  b.ps(
    "People increasingly use online platforms to decide where to eat, shop or obtain a service, and the quality of that decision depends on what the platform chooses to show. Platforms that rank by rating count and popularity create a feedback loop: businesses with many reviews attract more visitors and therefore even more reviews, while a business that opened last month has no reviews and is almost never displayed. This is a well-known cold-start problem. It disadvantages new owners, who often cannot afford paid promotion, and it disadvantages customers, who may never learn about a cheaper or better alternative a few streets away.",
    "Khojlo treats newness, price and value as first-class discovery criteria. A business registers its profile and is listed straight away. The system gives it a Verified badge automatically once the owner's email is verified, the listing is complete, the owner has taken a storefront photo in the app, and no report is open against it. Administrators review only the businesses that these checks refer to them. Listed businesses appear in a feed of newly opened and trending businesses. Customers can narrow results by category, location and price range, select two or three businesses and see them side by side, view them on a map, and ask a chatbot simple questions such as opening hours, services and current offers.",
    "Several technical concepts support this idea. A RESTful API is an interface style in which a client exchanges resources with a server over HTTP using standard methods; it keeps the Flutter application independent of the backend implementation [5]. Geolocation stores each business as a latitude and longitude pair so that results can be shown on a map and filtered by distance. Retrieval-Augmented Generation combines a text-generation model with a retrieval step, so that the model answers from passages retrieved from a trusted knowledge source instead of relying only on what it memorised during training [4]. In Khojlo that knowledge source is the platform's own business data, which keeps answers grounded in the information that owners have published."
  );

  b.section("Problem Statement");
  b.p("This section describes the problem from the point of view of the two groups it affects and states what the project must achieve.");
  b.ps(
    "Users who search for businesses, products or services in their local area rely on platforms that mostly rank well-established and highly rated businesses. As a result they often miss newly opened, better-priced or unique options. There is no structured way to find businesses that offer better value, so users open several listings and compare prices, services and ratings manually, which is slow. Business information on many platforms is also outdated or unstructured, which makes comparison harder still.",
    "Business owners, especially those who have only recently started, face the opposite difficulty. They must spend money on marketing to be seen, and even businesses with competitive prices or unique services stay overlooked because no platform gives them fair visibility. Existing systems such as Google Maps provide basic listings but do not promote new or value-driven businesses.",
    "The problem to be solved is therefore the design and development of a mobile and web platform that gives new and value-driven businesses fair visibility, lets customers search, filter and compare businesses on price and value, keeps business information trustworthy through automatic verification and moderation, and assists users through location services, messaging, personalised recommendations and an AI chatbot."
  );

  b.section("Current System");
  b.p("This section describes how users and business owners currently deal with the problem, using the platforms that are analysed in Section 1.11.");
  b.ps(
    "At present, a user who wants a new place to eat or shop typically opens a map application, types a category, and receives a list sorted largely by popularity and rating. To find something new or cheaper, the user scrolls through many listings, opens each one, and compares prices and services by hand, often switching between several applications. Newly opened businesses are rarely visible in this process because they lack reviews. A business owner has two choices: wait until enough reviews accumulate, or pay for advertising on a map or social media platform whose reach depends on algorithms that the owner cannot control.",
    "None of the current platforms provides a discovery feed dedicated to new businesses, a built-in comparison of businesses on price and value, or a verified profile that the owner controls and keeps up to date. Khojlo is designed to fill precisely these gaps."
  );

  b.section("Problem Solution");
  b.p("This section explains how Khojlo solves the problems stated above.");
  b.ps(
    "Khojlo gives new businesses visibility through a discovery feed that lists businesses opened within the last 30 days first, followed by trending and nearby businesses. Customers search with keywords and filters (category, price, rating, distance, open now, offers and verified only), sort the results, and compare two or three businesses side by side, so the manual comparison disappears. Owners get a free profile, offers, campaigns and basic analytics, and customers can message them directly.",
    "Trust is built into the platform. The system verifies each business automatically with four checks, the Verified badge tells customers that a listing passed them, and administrators decide the cases that the checks refer to them. Rule-based moderation flags likely spam, scams and fake reviews for an administrator to decide; nothing is hidden automatically. The chatbot and the recommender add convenience: the chatbot answers questions from stored business data only and refuses when the data holds no answer, and the recommender ranks businesses for each user from their interests and activity."
  );

  b.section("Objectives of the Proposed System");
  b.p("The objectives in [[t:objectives]] are specific and measurable; each one is checked in Chapter 5 or Chapter 6.");
  b.table("objectives", "Objectives of the proposed system", [1000, 8026], ["ID", "Objective"], [
    ["OB-1", "Show newly opened businesses first by default: a business created within the last 30 days ranks above an older business with the same text relevance in search, and appears in the New This Week row of the feed."],
    ["OB-2", "Let a customer find a business from the home screen in at most three interactions, and return search results within 3 seconds for 95% of requests."],
    ["OB-3", "Let a customer compare two to three businesses side by side on price, rating, services, offers and distance."],
    ["OB-4", "Verify a business automatically when it passes four checks (email, complete profile, storefront photo, clean record), and refer the other cases to an administrator."],
    ["OB-5", "Deliver a chat message to a recipient who has the app open within 2 seconds for 90% of messages, and to an offline recipient as a push notification."],
    ["OB-6", "Answer chatbot questions only from stored platform data, refuse when no relevant data exist, and respond within 5 seconds for 90% of questions."],
    ["OB-7", "Recommend businesses from each user's interests and activity, and measure the quality of the recommendations with Precision@K and Recall@K."],
    ["OB-8", "Protect user data: store passwords only as bcrypt hashes, throttle failed sign-ins, ask for privacy consent, and let users delete their account and data."],
  ]);

  b.section("Scope");
  b.p("This section defines the boundaries of the project: what the system includes and what it leaves out.");
  b.p("Khojlo is a business discovery and comparison platform for Android devices and modern web browsers. It covers user registration and sign-in with email and password or a Google account, email verification, password reset, profile management and saved lists, and it lets users give or withdraw privacy consent and delete their account. Business owners can register a business step by step, edit it, upload photos, define services, opening hours, offers and campaigns, answer reviews and messages, and view basic analytics. Customers can browse a discovery feed of new, trending and nearby businesses, search and filter, compare businesses, read and write reviews with photos, view businesses on a map, request a route, and chat with owners in real time. The platform sends push notifications through Firebase Cloud Messaging. Administrators work in an admin panel with queues for referred verifications, reports and automatic flags, account actions and an audit log. An AI chatbot built on Retrieval-Augmented Generation and a content-based recommender add assistance and personalisation. The system serves local businesses in selected categories such as restaurants, cafes, shops and service providers in one city at a time. Online ordering, payment processing, delivery, inventory management and iOS push notifications are outside the scope of the project.");

  b.sub3("Limitations and Constraints");
  b.p("[[t:limits]] lists the limitations and constraints that restrict what the system can do or how it is built.");
  b.table("limits", "Limitations and constraints of Khojlo", [1000, 8026], ["ID", "Limitation or constraint"], [
    ["LI-1", "The system needs an internet connection; it has no offline mode."],
    ["LI-2", "The accuracy of listings depends on the information that business owners provide."],
    ["LI-3", "Push notifications are delivered to Android devices and web browsers only; iOS push is out of scope because it needs a paid Apple Developer account."],
    ["LI-4", "The chatbot answers only from data stored in the platform and cannot answer questions outside it."],
    ["LI-5", "The system does not support online ordering, payments or delivery."],
    ["LI-6", "Map tiles, geocoding and routing depend on free public OpenStreetMap-based services whose usage limits apply."],
    ["LI-7", "Recommendations are content-based and need user interests or activity; a new user without either receives the general feed."],
    ["LI-8", "Automatic flagging is rule-based, so it can miss new kinds of abuse; every flag is decided by an administrator and nothing is hidden automatically."],
  ], { boldFirst: true });

  b.section("Modules");
  b.p("Khojlo is organised into ten modules. Each module groups related features, and each feature has an identifier (FE-n) that is used in the requirements and the test cases.");
  const mods = [
    ["Module 1: User Authentication and Profile Management", ["FE-1: Register with email and password and choose the Customer or Business Owner role.", "FE-2: Log in with email and password or with Google Sign-In.", "FE-3: Verify the email address and reset a forgotten password with one-time codes.", "FE-4: Update name, phone number, photo, interests and notification settings.", "FE-5: Save businesses into named lists (favourites).", "FE-6: Agree to the privacy policy and delete the account and its data."]],
    ["Module 2: Business Registration and Management", ["FE-1: Register a business step by step with category, location pin, contact details, photos, description, prices, opening hours and services.", "FE-2: Edit the business, its photos, hours and services.", "FE-3: Create offers with a deal type, value, dates and terms, and group them into a campaign.", "FE-4: View basic analytics: profile views, saves, a weekly views chart and message counts.", "FE-5: Become a business owner from a customer account."]],
    ["Module 3: Business Discovery Feed", ["FE-1: Browse new, trending and nearby businesses and categories.", "FE-2: Use Surprise me to see every listed business once in random order.", "FE-3: Receive push notifications about new businesses, offers and a trending digest."]],
    ["Module 4: Search, Filtering and Comparison", ["FE-1: Search by keyword with suggestions and recent searches.", "FE-2: Filter by category, price, rating, distance, open now, offers and verified only, and sort the results.", "FE-3: Compare two to three businesses side by side."]],
    ["Module 5: Reviews and Ratings", ["FE-1: Give a 1 to 5 star rating and a comment with up to three photos.", "FE-2: Let the owner reply publicly; edit or delete one's own review.", "FE-3: Mark reviews as helpful and report a review."]],
    ["Module 6: Maps and Location Integration", ["FE-1: View businesses on an interactive map and in a nearby carousel.", "FE-2: Let owners pick the business location with a map pin.", "FE-3: Preview a route to a business."]],
    ["Module 7: AI Chatbot Assistance (RAG)", ["FE-1: Ask questions about opening hours, services, prices and offers in natural language.", "FE-2: Answer only from stored platform data and refuse when nothing relevant is found."]],
    ["Module 8: Admin and Moderation", ["FE-1: Verify businesses automatically and refer the other cases to an administrator.", "FE-2: Decide reports and automatic flags, remove content, and warn, suspend, ban or reinstate accounts.", "FE-3: Publish Community Guidelines, notify affected users, and record every decision in an audit log.", "FE-4: Flag content with an AI classifier and show a Trust Score on business profiles."]],
    ["Module 9: Chat and Messaging", ["FE-1: Chat one to one between a customer and a business owner in real time, with unread counts and seen receipts.", "FE-2: Send photos, block a conversation, and report it to an administrator."]],
    ["Module 10: AI Personalisation and Recommendation", ["FE-1: Recommend businesses from the user's interests, saves, views and searches.", "FE-2: Show the reason for a recommendation, for example because you like cafes."]],
  ];
  mods.forEach(([t, items]) => { b.sub3(t); items.forEach(i => b.p(i, { after: 40, indent: { left: 360 }, align: "left" })); b.spacer(4); });

  b.section("Deliverables and Development Requirements");
  b.p("This section lists what the project delivers and the hardware and software that are needed to develop it.");
  b.p("The main deliverable is the Khojlo application, delivered as an Android application and a web application together with its backend services and database. In addition to the software, the project delivers the project proposal and feasibility report, the Software Requirements Specification, the Software Design Description, the test documentation, the source code with database migrations, and this final project report. Development needs a computer that can run the Flutter toolchain and an Android emulator or device, a PostgreSQL database, an internet connection, accounts for Firebase Cloud Messaging, Google Sign-In and an email service, and an API key for the language-model service used by the chatbot. The tools and technologies are listed in Section 1.12.");

  b.section("Related System Analysis and Literature Review");
  b.p("This section reviews the platforms and research that are closest to Khojlo and shows what the project adds.");
  b.sub3("Literature Review");
  b.p("The literature review covers general local-search platforms, review-driven platforms, social media business pages, retrieval-augmented question answering and recommender systems.");
  b.ps(
    "Google Maps is the most widely used platform for finding nearby businesses and offers location-based search, ratings, reviews and navigation. Its ranking, however, favours popular and highly rated places, so newly opened or lesser-known businesses are hard to find, and it provides no structured way to compare businesses by price or value. Yelp concentrates on community reviews, mainly for restaurants and services. Because its results depend heavily on the number and quality of reviews, businesses with few reviews gain little exposure. Facebook lets businesses keep pages and share promotions, but the reach of that content depends on feed algorithms and paid advertising, and the platform is not designed for structured discovery or comparison.",
    "On the research side, Lewis et al. introduced Retrieval-Augmented Generation as a way of combining a pretrained language model with an external, searchable knowledge store, and showed that this improves factual accuracy on knowledge-intensive tasks [4]. This is directly relevant to Khojlo, because a chatbot that answers questions about opening hours, prices and offers must reproduce stored facts correctly instead of inventing them. Content-based recommendation describes items by their attributes and recommends items similar to those a user has liked [6], [7]; it needs no ratings from other users, which suits a platform whose newest businesses have few reviews. The usability literature adds that people decide better when information is presented consistently and can be compared without effort [2], which motivates the structured profiles and the comparison view."
  );
  b.p("The review shows that existing platforms are strong at general search, reviews or social reach, but none of them treats the discovery of new and value-driven businesses as its main purpose. Khojlo is therefore a focused layer on top of the same idea that changes what is ranked and how businesses are presented. Because the chatbot retrieves its context from the platform database, its answers stay limited to published business information, which is a limitation that the project accepts.");

  b.sub3("Related System Analysis");
  b.p("[[t:related]] summarises the weaknesses of the three platforms and the solution that Khojlo proposes for each.");
  b.table("related", "Related system analysis with proposed project solution", [1700, 3600, 3726], ["Application name", "Weakness", "Proposed project solution"], [
    ["Google Maps", "Focuses on popular businesses, limited support for discovering new businesses, no structured comparison.", "Dedicated discovery feed for newly opened businesses and a comparison based on price, rating, services and offers."],
    ["Yelp", "Relies heavily on reviews, so new businesses lack visibility; no focus on unique offerings.", "Highlights new and unique businesses through structured listings and filtering; reviews rank by a count-weighted score."],
    ["Facebook", "Needs paid promotion for reach, discovery is unstructured and depends on algorithms.", "Gives organic visibility through structured discovery and category-based filtering, with free offers and campaigns."],
  ]);

  b.section("Tools and Technologies");
  b.p("[[t:techtools]] lists the tools, frameworks and technologies used in the project and explains why each one was selected.");
  b.table("techtools", "Tools and technologies for the proposed project", [2200, 1500, 2300, 3026], ["Tool or technology", "Version", "Purpose", "Rationale"], [
    ["Flutter and Dart", "Flutter 3.41+, Dart 3.11+", "Mobile and web user interface", "One code base for Android and the web."],
    ["Riverpod, go_router, dio", "2.6, 14, 5", "State management, navigation, HTTP client", "Testable state and typed routing."],
    ["Python and FastAPI", "Python 3.10+, FastAPI 0.115+", "Backend REST API and WebSocket", "Fast development, automatic validation and API documentation."],
    ["SQLAlchemy and Alembic", "2.0 and 1.14+", "Database access and schema migrations", "Typed models and versioned schema changes."],
    ["PostgreSQL (Supabase)", "14+", "Relational database", "Constraints, full-text search and managed hosting."],
    ["JWT and bcrypt", "-", "Access and refresh tokens; password hashing", "Stateless sessions and one-way password storage."],
    ["Google Sign-In", "google_sign_in 7", "Sign in with a Google account", "Familiar, password-free sign-in."],
    ["Firebase Cloud Messaging", "firebase_messaging 16", "Push notifications", "Free, reliable delivery to Android and the web."],
    ["MapLibre GL, OpenStreetMap", "maplibre_gl 0.27", "Map display", "Open data and no per-request fee."],
    ["OpenRouteService, Photon, Nominatim", "-", "Routes and address lookup", "Free OpenStreetMap-based services."],
    ["Claude API (Anthropic)", "-", "Language model of the RAG chatbot", "Strong instruction following for grounded answers."],
    ["pytest and flutter_test", "-", "Automated backend and app tests", "Standard test tools of each framework."],
    ["Visual Studio Code, Android Studio, Git and GitHub, Postman, Figma", "-", "Development, version control, API testing and design", "Common tools that the team already knew."],
  ], { size: 19 });

  b.section("Methodology and Software Lifecycle for This Project");
  b.p("Khojlo follows the Object-Oriented methodology for analysis and design and the Agile Scrum framework as its software development lifecycle [8].");
  b.ps(
    "In the object-oriented approach the system is modelled as a set of cooperating objects such as users, businesses, reviews, offers, saved lists and messages, each with its own attributes and behaviour. The development lifecycle is organised as sixteen two-week Scrum sprints, S0 to S15, running from 6 May to 14 December 2026, as shown in [[f:gantt]]. In every sprint the team selects items from the product backlog, designs, develops, tests and integrates them, demonstrates the result in a sprint review, and ends with a retrospective that feeds improvements into the next sprint.",
    "The sprints are grouped into four increments that end with the 10%, 30%, 60% and 100% evaluations, as listed in [[t:sprints]]. Increment 0 (S0 to S1) produces the requirements analysis and the SRS. Increment 1 (S2 to S5) produces the design (SDD) and the first three modules. Increment 2 (S6 to S10) completes search and comparison, reviews, maps, chat with push notifications, and admin and moderation. Increment 3 (S11 to S15) adds the AI chatbot, personalisation, performance, security and acceptance testing, and the deployment. Because Scrum is iterative and the three team members work in parallel, several modules are developed in the same sprint, and testing, documentation and the sprint ceremonies run through the whole project; the bars that share a sprint column in [[f:gantt]] show this parallel work, and the lighter bars show the activities that last for many sprints."
  );
  b.fig("gantt", "gantt_chart.png", "Agile Scrum development plan (Gantt chart) of Khojlo");
  b.table("sprints", "Sprint plan of Khojlo", [1500, 5626, 1900], ["Sprint", "Focus", "Increment"], [
    ["S0", "Requirement analysis; start of the SRS", "0 (10%)"],
    ["S1", "Software Requirements Specification (SRS); 10% evaluation", "0 (10%)"],
    ["S2", "System design (SDD); Module 1: user authentication and profile", "1 (30%)"],
    ["S3", "System design (SDD); Module 1; Module 2: business registration and management", "1 (30%)"],
    ["S4", "Module 2; Module 3: business discovery feed", "1 (30%)"],
    ["S5", "Module 3; 30% evaluation", "1 (30%)"],
    ["S6", "Module 4: search, filtering and comparison; Module 5: reviews and ratings", "2 (60%)"],
    ["S7", "Modules 4 and 5; Module 6: maps and location", "2 (60%)"],
    ["S8", "Module 6; Module 9: chat and messaging, push notifications", "2 (60%)"],
    ["S9", "Module 9; Module 8: admin and moderation", "2 (60%)"],
    ["S10", "Module 8; 60% evaluation", "2 (60%)"],
    ["S11", "Module 7: AI chatbot (RAG)", "3 (100%)"],
    ["S12", "Module 7; Module 10: AI personalisation and recommendation", "3 (100%)"],
    ["S13", "Modules 7 and 10; performance, security and system testing", "3 (100%)"],
    ["S14", "Module 10; system testing fixes and user acceptance testing; deployment", "3 (100%)"],
    ["S15", "Deployment and final documentation; 100% evaluation on 14 December 2026", "3 (100%)"],
  ]);

  b.sub3("Rationale behind Selected Methodology");
  b.p("This section explains why the Object-Oriented methodology and the Scrum lifecycle were selected for Khojlo.");
  b.ps(
    "The Object-Oriented methodology was chosen because the problem domain is made of clearly identifiable real-world entities, and mapping them to classes keeps the design close to the problem. It supports modular development, in which each module can be designed, implemented and tested separately, and it improves reuse and scalability. Both Dart and Python support object-oriented programming, so the same design carries over to the Flutter frontend and the FastAPI backend. The design also applies the Strategy pattern [9] to search, so that new search mechanisms can be added without changing the code that uses them.",
    "Scrum was chosen over a sequential model such as Waterfall because Khojlo consists of several fairly independent modules that can be delivered and integrated incrementally. A working increment at the end of each sprint allows features to be tested early, supervisor feedback to be applied quickly, and requirements to change without disrupting the whole plan. The regular reviews and retrospectives also give the team a reliable way to monitor progress against the four evaluations and to find problems while they are still cheap to fix."
  );

  b.section("Project Contribution");
  b.p("This section describes the original value that Khojlo adds compared with the existing solutions.");
  b.ps(
    "Khojlo makes newness a ranking criterion. In search, businesses created within the last 30 days rank above older ones with the same text relevance, and star ratings are compared with a count-weighted score, so a single five-star review does not outrank 4.8 stars from 12 reviews. The comparison view puts price, rating, services, offers and distance of two or three businesses on one screen.",
    "Verification is automatic and transparent. The four checks give the Verified badge without waiting for an administrator, the owner sees which check is still missing, and a change of name or location withdraws the badge until a new storefront photo is taken in the app. Moderation is rule-based and explainable: every flag names the rule that fired, nothing is hidden without an administrator's decision, and private message text is never scanned. The chatbot and the recommender use the platform's own data and refuse or fall back to the general feed instead of inventing results. The map layer is behind an interface, so another provider such as Google Maps can be used without changing the code that shows maps."
  );

  b.section("Relevance to Course Modules");
  b.p("This section explains how the project relates to the courses studied during the degree programme.");
  b.ps(
    "Software Engineering, Software Requirements Engineering and Software Design and Architecture underpin the whole project: requirements were gathered and documented through use cases and functional requirements, and the design is expressed through architecture, class, sequence and activity diagrams. Software Project Management is reflected in the Scrum sprint plan, the division of modules among the team members and the milestone-based tracking of progress.",
    "Database Systems is applied in the design of a relational schema in PostgreSQL with primary and foreign keys, unique constraints (for example one active review per user per business) and a soft-delete timestamp on reviews, offers and campaigns. Mobile Application Development and Web Engineering are applied through the Flutter and Dart frontend that runs on Android and the web from one code base and through the FastAPI backend with its REST and WebSocket interfaces. Human-Computer Interaction guided the design of the feed, the search and compare screens and the chat. Artificial Intelligence concepts are applied in the RAG chatbot and the recommender. Information Security is applied in password hashing, token-based sessions, sign-in throttling and privacy consent, and Software Quality Assurance and Testing is applied through automated backend and Flutter tests written with each module and through system and acceptance testing."
  );
};
