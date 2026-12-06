module.exports = (b) => {
  b.chapter("Design and Architecture");
  b.p("This chapter presents the Software Design Description (SDD) of Khojlo: its conceptual architecture, architecture style, data design and design models. The scenario-based models and the analysis-level system sequence diagram are in Chapter 2; this chapter gives the class-based models, the functional models and the behavioural models.");

  // ------------------------------------------------------------------ 3.1
  b.section("System Architecture");
  b.p("The conceptual architecture in [[f:arch]] gives the big picture: the main components, where each one runs, the technologies used and how data flow between them.");
  b.fig("arch", "architecture_conceptual.png", "Conceptual architecture of Khojlo");
  b.ps(
    "Khojlo has three tiers. The client tier is the Flutter application on an Android phone or in a web browser. It shows the screens, keeps the user's session in secure storage, draws maps with MapLibre and receives push messages through the Firebase client. The application tier is a FastAPI server. Its REST API serves the discovery, search, review, business, promotion, notification, moderation and account functions, and a realtime hub on a WebSocket carries chat messages, typing signals and read receipts. The data tier is a PostgreSQL database hosted on Supabase that holds all persistent data, including uploaded photos.",
    "Traffic between the tiers is encrypted: HTTPS for REST, WSS for chat and TLS for the database connection. The server also calls external services: Google for the verification of ID tokens, an SMTP server for one-time codes, Firebase Cloud Messaging for push, Photon and Nominatim for address lookup, OpenRouteService for routes, and the Claude API for the chatbot. The phone itself loads map tiles from OpenFreeMap. The AI modules (chatbot and recommender) run inside the application tier and are drawn with dashed lines in the diagram to set them apart as the AI modules. [[t:components]] explains the responsibility of each component, the technology used and the security mechanism that protects it."
  );
  b.table("components", "Technologies, components and security mechanisms used in the system architecture", [1500, 2600, 2300, 2626], ["Component", "Description", "Technology used", "Security mechanism"], [
    ["Mobile and web app", "User-facing interface for customers, owners and administrators.", "Flutter, Dart, Riverpod, go_router, dio", "TLS; tokens kept in secure storage; role-based navigation guard; input validation."],
    ["REST API", "Business logic and the endpoints for all modules.", "Python, FastAPI, Pydantic", "JWT access and refresh tokens; role checks on every route; request validation; sign-in throttling."],
    ["Realtime hub", "Live chat delivery, typing signals and read receipts.", "FastAPI WebSocket", "The first message must carry a valid access token; refresh tokens are refused; only conversation participants receive events."],
    ["Database", "Stores users, businesses, offers, reviews, conversations, notifications, moderation records and photos.", "PostgreSQL 14+ on Supabase, SQLAlchemy 2, Alembic", "TLS connection; bcrypt password hashes; ORM-bound parameters; constraints and cascades."],
    ["Background jobs", "Push delivery, offer expiry and the trending digest.", "FastAPI background tasks, Python", "Run on the server only; secrets in environment variables."],
    ["Push service", "Delivers notifications to devices.", "Firebase Cloud Messaging", "Device tokens are stored per user; invalid tokens are removed."],
    ["Map services", "Map tiles, address lookup and routes.", "MapLibre, OpenFreeMap, Photon, Nominatim, OpenRouteService", "No user data are sent except the searched text or coordinates."],
    ["Email service", "Sends verification and reset codes.", "SMTP server", "TLS; codes expire after 10 minutes and are limited per day."],
    ["AI services", "Chatbot answers and recommendations.", "Claude API, PostgreSQL full-text search", "API key kept on the server; the model receives only published business data."],
  ], { size: 19 });

  // ------------------------------------------------------------------ 3.2
  b.section("Architecture Style/Pattern");
  b.p("After the conceptual architecture, this section describes the internal style that divides the software into logical parts.");
  b.ps(
    "Khojlo uses a client–server architecture whose server is a layered, modular monolith. [[f:layered]] shows five layers. Layers 1 and 2 run on the phone: the presentation layer (screens, state providers, navigation and the design system) and the client data and device layer (repositories, the HTTP and WebSocket clients, location, maps, storage and push). Layers 3 to 5 run on the server: the API layer (routers, schemas and authentication dependencies), the business logic layer (services such as verification, moderation, search, reviews, chat and notifications) and the data access and storage layer (ORM models, sessions, migrations and PostgreSQL). Each layer calls only the layer directly below it. A security layer cuts across all of them: TLS, JWT tokens, bcrypt hashing, role-based access, input validation, secure token storage, rate and size limits and secrets kept in the environment.",
    "The style was chosen for three reasons. First, one deployable backend is simple to build, test and host for a three-person team, while the services layer keeps each module separate enough to change on its own. Second, the layers make the business rules independent of HTTP, so the same service functions serve REST routes, the WebSocket and background jobs, and they can be tested without a web server. Third, the design uses two patterns that keep it extensible: the Strategy pattern [9] for search, where a SearchEngine applies a list of SearchStrategy objects (keyword, category, location, area, price, rating, offer, verified and open-now filters) so that a new filter needs only a new class, and the Adapter idea for the external services, where maps, push, email and geocoding sit behind small interfaces so that a provider can be replaced, for example Google Maps for OpenStreetMap."
  );
  b.fig("layered", "architecture_layered.png", "Layered architecture of Khojlo");
  b.ps(
    "The UML package diagrams show how the source code is organised and which packages depend on which. In the backend ([[f:pkgback]]) the main package starts the application and depends on the API and database packages, the API package depends on the services and schemas, the services depend on the schemas, and every package depends on the foundation packages (models and core). The dependencies point downwards and there is no cycle. The search package is nested inside the services.",
    "The Flutter application ([[f:pkgflutter]]) is split into an app shell, feature packages and core packages. Features depend on the core packages (network, storage, maps, location, push, realtime, theme, models, ui and widgets) and on a few other features, for example the business pages use the reviews and chat features. The router in the core is the composition root that imports all features. The only upward dependency, drawn with a dashed arrow, is from the notifications feature to the router, which opens the right screen when a push notification is tapped."
  );
  b.fig("pkgback", "package_backend.png", "Package diagram of the backend");
  b.fig("pkgflutter", "package_flutter.png", "Package diagram of the Flutter application");
  b.p("The component diagram in [[f:component]] shows the main components with their provided and required interfaces. The mobile app requires the REST API and the realtime hub; the domain services require data access, which requires PostgreSQL, and the adapters for push, email, maps and AI connect the services to the external systems. The two AI components are drawn dashed to set them apart as the AI modules.");
  b.fig("component", "component_diagram.png", "Component diagram of Khojlo");

  // ------------------------------------------------------------------ 3.3
  b.section("Data Representation [Diagram + Description]");
  b.p("This section explains how the information domain of Khojlo is turned into data structures: the class diagrams of the domain, the relational data model of the database, and a data dictionary.");
  b.sub3("Class Diagrams");
  b.ps(
    "Part A of the class diagram ([[f:classa]]) is centred on the abstract class User, which holds the common attributes (id, email, full name, role, interests and the banned flag) and the operations register, login, updateProfile and deleteAccount. Customer, BusinessOwner and Administrator inherit from it; in the database they are the three values of User.role in a single users table. A BusinessOwner owns BusinessProfile objects, and each business is composed of its Services, OpeningHours, Offers, Campaigns and Media: when the business is deleted these parts are deleted with it. A Customer writes Reviews, keeps SavedLists that aggregate businesses, and searches and compares businesses. A Category classifies businesses, and the Administrator verifies them. The attributes carry a minus sign for private visibility and the operations a plus sign for public visibility.",
    "Part B ([[f:classb]]) shows the remaining classes in four groups. In the chat group a Customer starts a Conversation about a BusinessProfile, and the Conversation is composed of Messages, each with a sender and a receiver. In the notification group a User receives Notifications and registers DeviceTokens. In the moderation group a Customer files a BusinessReport about a business, a ModerationFlag concerns a business or other content and is resolved by an Administrator, and an Administrator performs ModerationActions that form the audit log. The last group holds SearchQuery and BusinessView, which record activity, and the two AI classes Recommender and RagChatbot, which only read existing data and add no new tables. Grey boxes in part B repeat a class from part A."
  );
  b.fig("classa", "class_diagram_a.png", "Class diagram of Khojlo, part A: users, businesses, offers, reviews and saved lists");
  b.fig("classb", "class_diagram_b.png", "Class diagram of Khojlo, part B: chat, notifications, moderation, activity and AI classes");

  b.sub3("Data Model");
  b.ps(
    "Khojlo uses a relational data model in PostgreSQL. The database has 28 tables. [[f:erd]] shows the 13 core tables and their relationships in crow's foot notation, and [[t:stores]] groups all 28 tables into the five data stores that appear in the data flow diagrams. Every row has an auto-incrementing integer primary key, related rows are linked by foreign keys, and unique constraints keep the data consistent, for example one active review per user and business, and one saved entry per list and business. Photos are stored in the database as processed binary rows in the media table, so no separate file store is needed.",
    "The central table is USER, which holds the account data and a role (customer, business owner or admin); there are no separate tables for the roles. A user with the owner role owns BUSINESS rows. Each business is classified by one CATEGORY, described by SERVICE and OPENING_HOURS rows, and publishes OFFER rows. A user writes REVIEW rows and keeps businesses in named SAVED_LIST rows, each holding SAVED_BUSINESS entries. A CONVERSATION links one customer to one business, and each MESSAGE belongs to a conversation and has a sender and a receiver. Users receive NOTIFICATION rows, and any user can file a BUSINESS_REPORT that an administrator resolves."
  );
  b.fig("erd", "erd_core.png", "Entity relationship diagram of Khojlo (13 core tables of 28)");
  b.table("stores", "Data stores of Khojlo", [2300, 3900, 2826], ["Data store", "Tables", "Purpose"], [
    ["D1 Users and favourites", "users, otp_codes, saved_lists, saved_businesses, search_queries", "Accounts, one-time codes, saved lists, search history"],
    ["D2 Businesses and offers", "businesses, categories, services, opening_hours, business_photos, media, offers, campaigns, campaign_offers, campaign_services, business_views", "Business listings, photos, offers, campaigns, view counts"],
    ["D3 Reviews", "reviews, review_photos, review_votes, review_reports", "Ratings, reviews and their reports"],
    ["D4 Messages and notifications", "conversations, messages, conversation_reports, notifications, device_tokens", "Chat and notifications"],
    ["D5 Moderation records", "business_reports, moderation_flags, moderation_actions", "Reports, automatic flags and the audit log"],
  ], { size: 19 });

  b.sub3("Data Dictionary");
  b.p("The main attributes of the entities are listed in [[t:dUser]] to [[t:dMsg]] (including [[t:dBiz]], [[t:dRev]], [[t:dSaved]] and [[t:dOffer]]), following the entity relationship diagram. Most tables have a created_at timestamp. Soft deletion (deleted_at) is used only for reviews, offers and campaigns; an administrator hides a review by setting is_approved to false, and deleting an account removes the user's data permanently.");
  const W3 = [2300, 1300, 5426];
  b.table("dUser", "Attributes of the USER entity", W3, ["Attribute", "Type", "Description"], [
    ["id", "integer", "Primary key."], ["full_name", "string", "Full name of the user."], ["email", "string", "Unique email address used for login."],
    ["hashed_password", "string", "bcrypt hash of the password (empty for accounts that only use Google)."], ["google_id", "string", "Unique Google account identifier, when the user signs in with Google."],
    ["role", "enum", "customer, business_owner or admin."], ["phone", "string", "Contact number."], ["interests", "json", "Categories the user is interested in, used for the feed and for recommendations."],
    ["is_verified", "boolean", "True once the email address is verified."], ["is_banned, suspended_until", "boolean, datetime", "Account standing set by an administrator."],
    ["privacy_consent_at", "datetime", "When the user agreed to the current privacy policy."], ["created_at", "datetime", "Creation time."],
  ], { size: 19 });
  b.table("dBiz", "Attributes of the BUSINESS entity", W3, ["Attribute", "Type", "Description"], [
    ["id", "integer", "Primary key."], ["owner_id", "integer", "Foreign key to the owner (USER)."], ["category_id", "integer", "Foreign key to CATEGORY (optional; Other uses custom_category)."],
    ["name, description, address, phone", "string, text", "Name, description, postal address and contact number."], ["latitude, longitude", "float", "Map pin used for the map and for distance."],
    ["price_level, price_min, price_max", "string, integer", "Price level and price range in rupees, used for filtering and comparison."], ["is_published", "boolean", "Whether the business is listed."],
    ["verification_status", "enum", "unverified, pending_review, needs_info, verified or rejected."], ["suspended_at", "datetime", "Set when an administrator suspends the listing."],
    ["rating, review_count", "float, integer", "Average rating and number of reviews, recalculated on every review change."], ["created_at", "datetime", "Creation time; used to decide whether the business is new."],
  ], { size: 19 });
  b.p("Opening hours are stored in OPENING_HOURS, services in SERVICE and photos in BUSINESS_PHOTO.");
  b.table("dRev", "Attributes of the REVIEW entity", W3, ["Attribute", "Type", "Description"], [
    ["id", "integer", "Primary key."], ["business_id, user_id", "integer", "Foreign keys to the reviewed business and the author."], ["rating", "integer", "1 to 5."],
    ["comment", "text", "Written feedback."], ["owner_reply", "text", "The owner's reply."], ["is_approved", "boolean", "False when an administrator has removed the review."],
    ["created_at, deleted_at", "datetime", "Creation time and soft-deletion time (when the author deletes the review)."],
  ], { size: 19 });
  b.table("dSaved", "Attributes of the SAVED_LIST and SAVED_BUSINESS entities", W3, ["Attribute", "Type", "Description"], [
    ["SAVED_LIST.id", "integer", "Primary key."], ["SAVED_LIST.user_id", "integer", "Foreign key to the owner of the list."], ["SAVED_LIST.name", "string", "Name of the list."],
    ["SAVED_BUSINESS.id", "integer", "Primary key."], ["SAVED_BUSINESS.list_id, business_id", "integer", "Foreign keys to the list and the saved business; the pair is unique."], ["SAVED_BUSINESS.created_at", "datetime", "Time of saving."],
  ], { size: 19 });
  b.table("dOffer", "Attributes of the OFFER entity", W3, ["Attribute", "Type", "Description"], [
    ["id", "integer", "Primary key."], ["business_id", "integer", "Foreign key to the business."], ["title, description", "string, text", "Title and description of the offer."],
    ["deal_type, deal_value", "enum, float", "Type (percent_off, amount_off, bogo, free_item or other) and value."], ["start_date, end_date", "date", "Period in which the offer is valid."],
    ["terms", "text", "Terms of the offer."], ["is_active", "boolean", "Whether the owner has switched the offer on."], ["deleted_at", "datetime", "Soft-deletion time."],
  ], { size: 19 });
  b.table("dMsg", "Attributes of the CONVERSATION and MESSAGE entities", W3, ["Attribute", "Type", "Description"], [
    ["CONVERSATION.id", "integer", "Primary key."], ["CONVERSATION.customer_id, business_id", "integer", "Foreign keys to the customer and the business; the pair is unique."],
    ["CONVERSATION.last_message_at", "datetime", "Time of the latest message."], ["CONVERSATION.blocked_by, closed_at", "string, datetime", "Set when a participant blocks, or an administrator closes, the conversation."],
    ["MESSAGE.id", "integer", "Primary key."], ["MESSAGE.conversation_id, sender_id", "integer", "Foreign keys to the conversation and the sender."],
    ["MESSAGE.receiver_id", "integer", "The user who receives the message, that is the other participant of the conversation. The receiver is always the other participant, so the system finds the receiver through the conversation and does not store it as a separate column; the attribute is shown here to make the intended receiver of a message explicit."],
    ["MESSAGE.body, from_business", "text, boolean", "Message text and whether the business side sent it."], ["MESSAGE.created_at", "datetime", "Time sent."],
  ], { size: 19 });
  b.p("[[t:rel]] summarises the relationships of the entity relationship diagram.");
  b.table("rel", "Relationships between entities", [2300, 1500, 2300, 2926], ["Entity A", "Cardinality", "Entity B", "Meaning"], [
    ["USER", "one to many", "BUSINESS", "A user with the owner role can register several businesses (owner_id)."],
    ["CATEGORY", "one to many", "BUSINESS", "A category classifies many businesses; a business has at most one."],
    ["BUSINESS", "one to many", "SERVICE, OPENING_HOURS, OFFER", "A business has several services, opening-hours rows and offers."],
    ["USER, BUSINESS", "one to many", "REVIEW", "A user writes several reviews, one per business; a business receives several."],
    ["USER", "one to many", "SAVED_LIST", "A user keeps several named lists."],
    ["SAVED_LIST, BUSINESS", "one to many", "SAVED_BUSINESS", "A list holds several saved businesses; a business can be in several lists."],
    ["USER, BUSINESS", "one to many", "CONVERSATION", "A customer has one conversation per business."],
    ["CONVERSATION", "one to many", "MESSAGE", "A conversation contains several messages."],
    ["USER", "one to many", "MESSAGE, NOTIFICATION", "A user sends and receives messages and receives notifications."],
    ["BUSINESS", "one to many", "BUSINESS_REPORT", "A business can be reported several times; each report has a reporter and, once decided, an administrator."],
  ], { size: 19 });

  // ------------------------------------------------------------------ 3.4
  b.section("Process Flow/Representation");
  b.p("The process models show how work and data flow through the system. Khojlo follows the object-oriented approach, so the core workflow is shown with an activity diagram and the data movement with data flow diagrams.");
  b.sub3("Activity Diagram");
  b.p("The activity diagram in [[f:activity]] shows the workflow Verify a business listing (UC-4) with three swimlanes: the business owner, the Khojlo system and the administrator.");
  b.fig("activity", "activity_diagram.png", "Activity diagram of the business verification workflow");
  b.p("The owner completes the listing and takes a storefront photo in the app. The system re-runs the four checks (email, profile, storefront and record). If all four pass, it marks the business Verified and notifies the owner. If the first three pass and a report or flag is open, it refers the business to the administrator and marks it Pending review. Otherwise it shows what is still missing and the owner fixes it. The administrator reviews the listing, reports and flags and decides: approve (Verified), request more information (Needs info, after which the owner answers and the case returns to the administrator) or reject (Rejected, after which the owner may ask again). An approval forks into two independent activities, writing the audit log entry and notifying the owner, which join before the flow ends.");
  b.sub3("Data Flow Diagrams");
  b.p("The context diagram in [[f:dfd0]] shows Khojlo as one process and the data it exchanges with its eight external entities: Customer, Business Owner, Admin, Google Sign-In, Email Service, AI Model API, OpenStreetMap / Google Maps and Firebase Cloud Messaging.");
  b.fig("dfd0", "dfd_context.png", "Data flow diagram, Level 0 (context diagram) of Khojlo");
  b.p("The Level 1 diagram in [[f:dfd1]] divides the system into seven processes, one for each group of modules: 1.0 Manage Accounts and Profiles, 2.0 Manage Businesses and Offers, 3.0 Discover Businesses, Search and Maps, 4.0 Manage Reviews and Ratings, 5.0 Chat and Notifications, 6.0 Moderate and Verify, and 7.0 Answer Questions (the AI chatbot). It also shows the five data stores D1 to D5 of [[t:stores]]; D2 is drawn three times to keep the lines short. The flows are balanced with the context diagram: every flow of Level 0 enters or leaves one of the seven processes.");
  b.fig("dfd1", "dfd_level1.png", "Data flow diagram, Level 1 of Khojlo");

  // ------------------------------------------------------------------ 3.5
  b.section("Design Models [along with descriptions]");
  b.p("This section presents the remaining design models: a design sequence diagram of a core use case and a state machine diagram of the business.");
  b.sub3("Sequence Diagram");
  b.p("The design sequence diagram in [[f:seq]] opens the system box of [[f:ssd]] and shows the backend classes that take part in Submit Review and Rating (UC-9). Every message is an operation of the class that receives it.");
  b.fig("seq", "sequence_write_review.png", "Design sequence diagram of Submit Review and Rating (UC-9)");
  b.p("The mobile app calls createReview on the ReviewsRouter. The router loads the business and refuses with 403 when the customer is the owner, or with 409 when the customer already has an active review. Otherwise it resolves the photos, adds the review to the database session, flushes it and asks the ReviewService to refresh the rating, which reads the new average and count. The router then asks the ModerationRules to check the review, which scans the text and, for a five-star review, checks whether many five-star reviews arrived in a short time (a review burst). It asks the NotificationService to notify the owner, commits, and returns 201 with the review. After the response, a background PushJob sends the notification through the FcmSender.");
  b.sub3("State Machine Diagram");
  b.p("The state machine diagram in [[f:state]] has two regions that describe one business: its verification status and its visibility. Transitions are labelled event [guard] / action.");
  b.fig("state", "state_machine.png", "State machine diagram of a business: verification status and visibility");
  b.p("A new business starts as Unverified. When the four checks pass it becomes Verified, and when they pass except for the clean record it becomes Pending review. From Pending review an administrator can verify it, reject it or ask for more information, which moves it to Needs info until the owner answers. A verified business returns to Unverified when its name or location changes, because the storefront photo is deleted and must be taken again. In the second region a business is Published until an administrator suspends it, and it becomes Published again when the suspension is lifted; a suspended business is not shown to customers and the automatic checks leave it alone. Deleting the business ends both regions from any state.");
};
