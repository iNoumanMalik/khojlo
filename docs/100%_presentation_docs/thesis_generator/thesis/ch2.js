module.exports = (b) => {
  b.chapter("Requirement Analysis");
  b.p("This chapter presents the Software Requirements Specification (SRS) of Khojlo: its user classes, use cases, functional and non-functional requirements, and external interfaces. The requirements follow the SRS document (version 1.3) that the team kept up to date during development.");

  b.section("User Classes and Characteristics");
  b.p("Three classes of human users and five external systems interact with Khojlo; [[t:users]] describes the users and the characteristics that matter for the design.");
  b.table("users", "User classes and their characteristics", [1700, 3300, 4026], ["User class", "What they do", "Characteristics"], [
    ["Customer", "Browses the feed, searches, filters and compares businesses, reads and writes reviews, saves businesses, views maps and routes, chats with owners, receives notifications, and asks the chatbot.", "Uses the system often and for short sessions, mostly on an Android phone. Needs no technical skill. Expects results quickly and in a clear layout."],
    ["Business owner", "Registers and edits a business, manages photos, services, hours, offers and campaigns, answers reviews and messages, and reads analytics.", "Uses the system daily or weekly. Basic digital skills. Needs a short registration flow and clear feedback on what is missing for verification. A customer can become an owner from the Business tab."],
    ["Administrator", "Reviews the businesses referred by the automatic checks, decides reports and flags, acts on accounts, and reads the audit log.", "Few in number, trained users who use the admin panel on a phone or browser. Needs queues, evidence and a record of every decision."],
    ["External systems", "Google Sign-In, an email service (SMTP), Firebase Cloud Messaging, an AI model API (Claude) and a map provider (OpenStreetMap, with Google Maps possible).", "Called by the backend; they have no user interface of their own."],
  ]);

  b.section("Use Case Diagram(s)");
  b.p("The use case diagram in [[f:usecase]] shows the actors of Khojlo and the functions that each of them performs inside the system boundary. Primary actors are on the left and the secondary actors, the external systems, are on the right.");
  b.fig("usecase", "use_case.png", "Use case diagram of Khojlo", { landscape: false });
  b.ps(
    "Three human actors interact with the system. The Customer registers and logs in, manages a profile and preferences, browses the business feed, searches, filters and compares businesses, views business details and the map, saves favourites, submits reviews and ratings, messages businesses, reports content, receives notifications, and asks the AI chatbot. The Business Owner logs in, manages a profile, registers a business and sets its location, manages the business profile, offers and campaigns, responds to customer messages, replies to reviews, and views analytics. The Admin verifies the businesses that the automatic checks refer, manages content and users, and monitors the system.",
    "The diagram also shows relationships between use cases. Register Account includes Verify Email and Accept Privacy Policy, and Register Business includes Set Location on Map, because each is always performed with the base use case. Sign in with Google and Reset Password extend Login, Manage Preferences and Delete Account extend Manage Profile, and Filter and Compare extends Search Businesses, because each is an optional addition. Five external systems take part as secondary actors: Google Sign-In supplies the identity token for Google login, an email service sends verification and reset codes, the AI model API produces chatbot answers, Firebase Cloud Messaging delivers push notifications, and a map provider (OpenStreetMap, with Google Maps possible) supplies map display, address lookup and routes. Personalised recommendations appear inside Browse Business Feed, which orders the feed rows for each user."
  );
  b.p("[[t:uclist]] lists the 31 use cases of the diagram with their primary and secondary actors and the matching identifiers of the SRS.");
  b.table("uclist", "Summary of use cases", [900, 3400, 2300, 1400, 1026], ["ID", "Use case", "Primary actor", "Secondary actor", "SRS"], [
    ["UC-1", "Login", "Customer, Business Owner, Admin", "-", "UC-1"],
    ["UC-2", "Manage Profile", "Customer, Business Owner", "-", "UC-2"],
    ["UC-3", "Register Business", "Business Owner", "-", "UC-10"],
    ["UC-4", "Verify Business", "System (automatic checks), Admin", "-", "UC-12"],
    ["UC-5", "Manage Offers and Campaigns", "Business Owner", "-", "UC-11"],
    ["UC-6", "Search Businesses", "Customer", "-", "UC-4"],
    ["UC-7", "Filter and Compare Businesses", "Customer", "-", "UC-5"],
    ["UC-8", "View Business Details", "Customer", "-", "UC-6"],
    ["UC-9", "Submit Review and Rating", "Customer", "FCM", "UC-7"],
    ["UC-10", "Save to Favorites", "Customer", "-", "FR-7"],
    ["UC-11", "Use AI Chatbot", "Customer", "AI model API", "UC-8"],
    ["UC-12", "Message a Business", "Customer", "-", "UC-13"],
    ["UC-13", "Manage Content", "Admin", "-", "UC-16"],
    ["UC-14", "Browse Business Feed", "Customer", "-", "UC-3"],
    ["UC-15", "View Business Analytics", "Business Owner", "-", "FR-20"],
    ["UC-16", "Manage Users", "Admin", "-", "UC-17"],
    ["UC-17", "Monitor System", "Admin", "-", "UC-18"],
    ["UC-18", "Register Account", "Customer, Business Owner", "-", "FR-1"],
    ["UC-19", "Verify Email (included in UC-18)", "Customer, Business Owner", "Email service", "FR-17"],
    ["UC-20", "Accept Privacy Policy (included in UC-18)", "Customer, Business Owner", "-", "FR-31"],
    ["UC-21", "Sign in with Google (extends UC-1)", "Customer, Business Owner", "Google Sign-In", "FR-2"],
    ["UC-22", "Reset Password (extends UC-1)", "Customer, Business Owner", "Email service", "FR-17"],
    ["UC-23", "Manage Preferences (extends UC-2)", "Customer", "-", "FR-16"],
    ["UC-24", "Delete Account (extends UC-2)", "Customer, Business Owner", "-", "FR-32"],
    ["UC-25", "Set Location on Map (included in UC-3)", "Business Owner", "Map provider", "FR-12"],
    ["UC-26", "Report Content", "Customer, Business Owner", "-", "FR-19"],
    ["UC-27", "Receive Notifications", "Customer, Business Owner", "FCM", "UC-15"],
    ["UC-28", "Reply to Reviews", "Business Owner", "-", "FR-6"],
    ["UC-29", "Respond to Customer Messages", "Business Owner", "-", "UC-14"],
    ["UC-30", "Manage Business Profile", "Business Owner", "-", "FR-9"],
    ["UC-31", "View Map and Directions", "Customer", "Map provider", "UC-9"],
  ], { size: 19 });

  b.section("Requirement Identifying Technique");
  b.p("The functional requirements of Khojlo were identified with the Use Case Modelling technique, supported by screen mock-ups.");
  b.ps(
    "Use case modelling was chosen because Khojlo is an interactive application in which several kinds of users and external systems work towards clear goals [10]. The team first listed the actors and the goal of each one, drew the use case diagram of [[f:usecase]], and wrote a description for every use case with its trigger, preconditions, normal flow, alternative flows, exceptions and business rules. Each step of a normal flow that the system must perform became a functional requirement of the form ‘The system shall ...’ [3], and each rule that controls the behaviour became a numbered business rule (BR-1 to BR-22).",
    "Screen mock-ups made in Figma helped the team and the supervisor to check the flows before development. The mock-ups are not the final screens; the built screens are shown in Section 4.6. Every requirement received an identifier, a source, a rationale, its business rule, its dependencies and a priority in the SRS, whose structure follows ISO/IEC/IEEE 29148 [11], and [[t:fr]] in the next section lists them with the use case from which each was derived."
  );

  b.section("Functional Requirements");
  b.p("The functional requirements describe what the system shall do. They are written at feature level, and each has an identifier, a testable statement, the use case it comes from and, where a policy controls the behaviour, a business rule.");
  b.table("fr", "Functional requirements of Khojlo", [760, 4466, 1100, 2700], ["ID", "Requirement", "Use case", "Business rule"], [
    ["FR-1", "**User Registration.** The system shall let a user create an account with an email address and password and choose the Customer or Business Owner role.", "UC-18", "BR-1: the email must be unique."],
    ["FR-2", "**User Login.** The system shall let a user log in with email and password or with Google Sign-In. Suspended and banned accounts cannot sign in.", "UC-1, UC-21", "BR-2: credentials must be validated."],
    ["FR-3", "**Search Businesses.** The system shall let users search businesses by keyword across names, categories, services, descriptions and addresses, with suggestions and recent searches.", "UC-6", "Results rank by relevance."],
    ["FR-4", "**Filter Businesses.** The system shall let users filter results by category, price, rating, distance, open now, offers and verified only, and sort them.", "UC-7", "None."],
    ["FR-5", "**View Business Details.** The system shall display a business's photos, services, hours, offers, reviews, contact details and location.", "UC-8", "BR-3: suspended businesses are not displayed; verified ones carry the Verified badge."],
    ["FR-6", "**Submit Reviews.** The system shall let a signed-in user, who is not the owner, give one 1 to 5 star review per business with an optional comment and photos, and let the owner reply.", "UC-9, UC-28", "BR-4: one active review per business per user."],
    ["FR-7", "**Save Favorites.** The system shall let users save businesses into named lists.", "UC-10", "A business is saved once per list."],
    ["FR-8", "**Business Registration.** The system shall let owners register a business step by step with name, category, location pin, contact details, photos, description, prices, opening hours and services.", "UC-3, UC-25", "BR-7: valid coordinates are required. A business is listed on publication."],
    ["FR-9", "**Manage Business Profile.** The system shall let owners edit their own business, photos, hours and services.", "UC-30", "Only the owner can edit."],
    ["FR-10", "**Manage Promotions.** The system shall let owners create offers (deal type and value, dates, terms) and promotional campaigns.", "UC-5", "An offer is shown only between its dates and while active."],
    ["FR-11", "**Discovery Feed.** The system shall display new, trending and nearby businesses, with category browsing.", "UC-14", "BR-6: new businesses are prioritised."],
    ["FR-12", "**Map Integration.** The system shall display businesses on an interactive map, let owners set a map pin, and show a route to a business.", "UC-31, UC-25", "BR-7: valid GPS coordinates."],
    ["FR-13", "**AI Chatbot.** The system shall answer business-related questions using Retrieval-Augmented Generation over the platform's data.", "UC-11", "BR-8: answers use stored platform data only."],
    ["FR-14", "**Business Verification.** The system shall give the Verified badge automatically when the owner's email is verified, the listing is complete, a storefront photo is taken in the app and no report or flag is open; other cases are referred to an admin.", "UC-4", "BR-9: only the checks or an admin verify; only an admin rejects, revokes or suspends."],
    ["FR-15", "**Content Moderation.** The admin shall be able to remove spam and inappropriate reviews, conversations and listings.", "UC-13", "BR-10: removal follows the Community Guidelines and the affected people are told why."],
    ["FR-16", "**Manage Profile.** The user shall be able to update name, phone number, profile photo, interests and notification settings.", "UC-2, UC-23", "BR-1."],
    ["FR-17", "**Email Verification and Password Reset.** The system shall verify an email address and let a forgotten password be reset with one-time codes sent by email.", "UC-19, UC-22", "BR-11: codes expire after 10 minutes; attempts and resends are limited."],
    ["FR-18", "**Compare Businesses.** The system shall let users compare two to three businesses side by side on price, rating, services, offers and distance.", "UC-7", "BR-12: two to three businesses at a time."],
    ["FR-19", "**Report Content.** The user shall be able to report a review, a conversation they take part in, or a business, giving a reason.", "UC-26", "BR-13: one report per user per item."],
    ["FR-20", "**Business Analytics.** The system shall show owners basic analytics: profile views, saves, a weekly views chart and message counts.", "UC-15", "None."],
    ["FR-21", "**Push Notifications.** The system shall notify users by push about new businesses, offers, reviews and replies, messages and a trending digest, with per-type settings.", "UC-27", "BR-14: sent only to users who allowed them."],
    ["FR-22", "**Personalized Recommendations.** The system shall recommend businesses from the user's interests and activity (saves, views and searches).", "UC-14", "None."],
    ["FR-23", "**Send Message to Business.** The user shall be able to send a message to a business from its profile or from an existing conversation.", "UC-12", "BR-15: only the two participants can read it, unless a participant reports it."],
    ["FR-24", "**Respond to Customer Messages.** Business owners shall be able to read and reply to customer messages in real time.", "UC-29", "BR-16: only the owner replies for the business."],
    ["FR-25", "**Manage Conversations.** The system shall list each user's conversations with the latest message and unread count, and mark messages read when opened.", "UC-12, UC-29", "None."],
    ["FR-26", "**Account Moderation.** The admin shall be able to warn, suspend, ban or reinstate an account.", "UC-16", "BR-17: every action gives a reason; admin accounts cannot be acted on."],
    ["FR-27", "**Automatic Flagging.** The system shall flag likely spam, scams, adult or prohibited content, fake reviews and duplicate listings for an admin to decide.", "UC-13", "BR-18: a flag never hides content; private message text is never scanned."],
    ["FR-28", "**Block a Conversation.** Either participant shall be able to block a conversation.", "UC-12", "BR-19: only the blocker can unblock."],
    ["FR-29", "**Community Guidelines and Notices.** The system shall publish Community Guidelines and notify users of decisions about their content, accounts and reports.", "UC-13, UC-27", "These notices cannot be turned off."],
    ["FR-30", "**Moderation Audit Log.** The system shall record every verification and moderation decision.", "UC-17", "BR-20: entries cannot be edited or deleted from the app."],
    ["FR-31", "**Privacy Consent.** The system shall show a privacy policy and require agreement before use, recording the version and time.", "UC-20", "BR-21: consent is never pre-ticked."],
    ["FR-32", "**Delete Account.** The user shall be able to permanently delete their account and data from the app.", "UC-24", "BR-22: the password is needed (not for Google-only accounts); it cannot be undone."],
  ], { size: 19 });

  b.section("Detailed Use Case");
  b.p("A fully dressed description is given for each main use case. Trivial use cases such as Login and Edit Profile are covered by the summary in [[t:uclist]]. The descriptions are given in [[t:uc3]] (Register Business), [[t:uc4]] (Verify Business), [[t:uc5]] (Manage Offers and Campaigns), [[t:uc7]] (Filter and Compare Businesses), [[t:uc9]] (Submit Review and Rating), [[t:uc11]] (Use AI Chatbot), [[t:uc12]] (Message a Business), [[t:uc13]] (Manage Content) and [[t:uc26]] (Report Content).");

  b.kv("uc3", "Detailed use case: Register Business (UC-3)", [
    ["Use case ID", "UC-3"], ["Use case name", "Register Business"], ["Actors", "Primary: Business Owner. Secondary: map provider (UC-25)."],
    ["Description", "Creates a business listing. The listing is published straight away and the system then checks it for the Verified badge (UC-4)."],
    ["Preconditions", "The user is logged in. A customer who selects Register becomes a business owner first."],
    ["Postconditions", "The business is saved and published. The verification checks have run; the status is Unverified, or Verified if every check passes."],
    ["Normal flow", "1. The owner opens the registration form.\n2. The owner enters, step by step, the name, category, location and contact details (address, phone, map pin), photos, description and prices, opening hours and services.\n3. The owner reviews and publishes.\n4. The system validates and saves the business.\n5. The system lists the business and runs the verification checks.\n6. The system shows the listing and any check that is still missing."],
    ["Alternative flows", "A1: Required fields are missing or invalid, so the system shows validation errors.\nA2: The category is Other, so the owner describes the business in their own words."],
    ["Exceptions", "E1: The server cannot save the data, so the owner is asked to try again.\nE2: The map pin is not a valid coordinate (BR-7)."],
    ["Business rules", "Name, category, address and a valid map pin are required. A gallery holds up to 10 photos. The Verified badge is given only through UC-4."],
  ]);

  b.kv("uc4", "Detailed use case: Verify Business (UC-4)", [
    ["Use case ID", "UC-4"], ["Use case name", "Verify Business"], ["Actors", "Primary: System (automatic checks). Secondary: Admin, who decides the cases the checks refer."],
    ["Description", "Gives the Verified badge to a business that passes the verification checks and lets an administrator decide the businesses that the checks refer."],
    ["Trigger", "The owner completes a check (email, listing, storefront photo), or the checks refer a business to an administrator."],
    ["Preconditions", "The business is listed. For the administrator: logged in as an admin."],
    ["Postconditions", "The status is Verified, Pending review, Needs info or Rejected, and the owner is notified."],
    ["Normal flow", "1. The system runs the checks: owner's email verified, listing complete, storefront photo taken in the app, and no open report or flag.\n2. If all pass, the business is marked Verified.\n3. If the first three pass and the record has a problem, the business is referred to an administrator.\n4. The administrator reviews the details, the storefront photo, the reports and the flags.\n5. The administrator approves or rejects, and the owner is notified."],
    ["Alternative flows", "A1: The administrator asks for more information and the owner answers.\nA2: The administrator revokes a badge.\nA3: Changing the name or location of a verified business removes the badge until a new storefront photo is taken."],
    ["Exceptions", "E1: A check fails and the owner is told what is missing."],
    ["Business rules", "BR-9. Businesses are listed without waiting for verification; verification is automatic and administrators review only the referred cases."],
  ]);

  b.kv("uc5", "Detailed use case: Manage Offers and Campaigns (UC-5)", [
    ["Use case ID", "UC-5"], ["Use case name", "Manage Offers and Campaigns"], ["Actors", "Primary: Business Owner."],
    ["Description", "Creates, updates, activates and deactivates promotional offers and groups offers into a promotional campaign."],
    ["Preconditions", "The owner is logged in and owns a business. Activating an offer or publishing a campaign needs a verified business."],
    ["Postconditions", "The offer or campaign is saved and, when active and within its dates, is shown to customers; followers of the business are notified."],
    ["Normal flow", "1. The owner opens Offers for a business.\n2. The owner enters title, description, deal type and value, start date, end date and terms.\n3. The system validates the dates and the deal value.\n4. The owner activates the offer.\n5. The system saves it, checks it for scam wording and notifies customers who saved the business."],
    ["Alternative flows", "A1: The owner deactivates or deletes an offer.\nA2: The owner adds offers to a campaign and publishes it."],
    ["Exceptions", "E1: The end date is before the start date.\nE2: An unrealistic discount (above 90%) is flagged for an administrator."],
    ["Business rules", "An offer is shown only between its start and end dates and while it is active. A business has at most one campaign at a time."],
  ]);

  b.kv("uc7", "Detailed use case: Filter and Compare Businesses (UC-7)", [
    ["Use case ID", "UC-7"], ["Use case name", "Filter and Compare Businesses"], ["Actors", "Primary: Customer."],
    ["Description", "Narrows search results by category, price, rating, distance, open now, offers and verified status, and compares two or three selected businesses side by side. It extends Search Businesses (UC-6)."],
    ["Preconditions", "Search results are displayed."],
    ["Postconditions", "The filtered list or the comparison view is displayed."],
    ["Normal flow", "1. The customer opens the filters and chooses values.\n2. The system returns the matching published businesses, sorted as chosen.\n3. The customer selects two or three businesses and chooses Compare.\n4. The system shows price, rating, services, offers and distance side by side."],
    ["Alternative flows", "A1: The customer clears the filters."],
    ["Exceptions", "E1: No business matches, so the system shows an empty result with a hint.\nE2: A filter combination is invalid (for example distance without a location), so the system explains why."],
    ["Business rules", "BR-12: a comparison holds two to three businesses. Only published businesses that are not suspended are returned."],
  ]);

  b.kv("uc9", "Detailed use case: Submit Review and Rating (UC-9)", [
    ["Use case ID", "UC-9"], ["Use case name", "Submit Review and Rating"], ["Actors", "Primary: Customer. Secondary: Firebase Cloud Messaging (push to the owner)."],
    ["Description", "Allows a customer to rate a business from 1 to 5 stars and write a review with up to three photos."],
    ["Trigger", "The customer selects Write a review on a business."],
    ["Preconditions", "The customer is logged in and the business is published."],
    ["Postconditions", "The review is stored, the average rating and the review count of the business are recalculated, and the owner is notified."],
    ["Normal flow", "1. The customer opens the business details and selects Write a review.\n2. The customer chooses a rating, optionally writes a comment and adds up to three photos.\n3. The customer submits the review.\n4. The system checks that the customer is not the owner and has no active review of this business.\n5. The system stores the review and recalculates the rating.\n6. The system checks the text against the moderation rules and notifies the owner."],
    ["Alternative flows", "A1: The customer edits or deletes the review later; the rating is recalculated."],
    ["Exceptions", "E1: The customer owns the business, so the system refuses (the owner can reply instead).\nE2: The customer already reviewed the business, so the system asks to edit the existing review.\nE3: The rating is outside 1 to 5 or the text is too long.\nE4: The customer is not signed in."],
    ["Business rules", "BR-4: one active review per business per user. The owner cannot review their own business."],
  ]);

  b.kv("uc11", "Detailed use case: Use AI Chatbot (UC-11)", [
    ["Use case ID", "UC-11"], ["Use case name", "Use AI Chatbot"], ["Actors", "Primary: Customer. Secondary: AI model API (Claude)."],
    ["Description", "Answers a question about businesses in natural language, using only data stored in the platform."],
    ["Trigger", "The customer opens the chatbot and sends a question."],
    ["Preconditions", "The customer is logged in and published businesses exist."],
    ["Postconditions", "An answer, or a statement that no information is available, is displayed together with the businesses it is based on."],
    ["Normal flow", "1. The customer types a question or chooses a suggested one.\n2. The system retrieves the most relevant published, non-suspended businesses with PostgreSQL full-text search and structured filters.\n3. The system sends the question and the retrieved facts to the language model and instructs it to answer only from them.\n4. The system displays the answer with links to the businesses used."],
    ["Alternative flows", "A1: The customer asks a follow-up question."],
    ["Exceptions", "E1: No relevant business data are found, so the system says it has no information instead of guessing.\nE2: The AI service is unavailable, so the system shows an error and asks the customer to try again."],
    ["Business rules", "BR-8: responses are based on stored platform data only (LI-4)."],
  ]);

  b.kv("uc12", "Detailed use case: Message a Business (UC-12)", [
    ["Use case ID", "UC-12"], ["Use case name", "Message a Business"], ["Actors", "Primary: Customer. The owner's replies are in UC-29."],
    ["Description", "Sends an inquiry about products, services, prices, availability or appointments to a business."],
    ["Trigger", "The customer selects Message on a business profile."],
    ["Preconditions", "The customer is logged in and the business is published."],
    ["Postconditions", "The message is stored in the conversation, marked unread for the receiver and delivered live over a WebSocket; if the receiver is not in the app a push notification is sent."],
    ["Normal flow", "1. The customer opens the business profile and selects Message.\n2. The system opens the existing conversation with this business or creates one.\n3. The customer types a message or attaches a photo and sends it.\n4. The system stores the message and delivers it to the owner."],
    ["Alternative flows", "A1: The customer continues a conversation from the Chat tab."],
    ["Exceptions", "E1: The message is empty or too long.\nE2: The conversation is blocked or closed.\nE3: The customer owns the business, so the system refuses."],
    ["Business rules", "BR-15: one conversation per customer and business, readable only by its two participants unless it is reported. BR-19: either participant can block the conversation."],
  ]);

  b.kv("uc13", "Detailed use case: Manage Content (UC-13)", [
    ["Use case ID", "UC-13"], ["Use case name", "Manage Content"], ["Actors", "Primary: Admin."],
    ["Description", "Decides on reported and automatically flagged reviews, conversations, businesses, offers and campaigns, and removes spam, fake or inappropriate content."],
    ["Preconditions", "The administrator is logged in and a report or a flag is open."],
    ["Postconditions", "The content is removed or kept, the reports and flags are resolved, the people affected and the reporters are notified, and the decision is logged."],
    ["Normal flow", "1. The administrator opens the reports or flags queue.\n2. The administrator opens an item and reviews the content, the reports and the flags.\n3. The administrator removes it, giving a reason from the Community Guidelines, or keeps it.\n4. The system records the decision in the audit log and notifies the people affected and the reporters."],
    ["Alternative flows", "A1: The administrator dismisses the report and the content stays.\nA2: The administrator also acts on the account (UC-16)."],
    ["Exceptions", "E1: Another administrator already resolved the item."],
    ["Business rules", "BR-10 and BR-13. Only administrators can remove content. A removed review is hidden and kept, and every decision is written to the audit log. Nothing is hidden automatically."],
  ]);

  b.kv("uc26", "Detailed use case: Report Content (UC-26)", [
    ["Use case ID", "UC-26"], ["Use case name", "Report Content"], ["Actors", "Primary: Customer or Business Owner."],
    ["Description", "Reports a review, a conversation the user takes part in, or a business, giving a reason, so that an administrator can decide (UC-13)."],
    ["Preconditions", "The user is logged in."],
    ["Postconditions", "The report is stored with the status open and appears in the administrator's reports queue."],
    ["Normal flow", "1. The user selects Report on a review, a conversation or a business.\n2. The user chooses a reason and adds an optional note.\n3. The system stores the report and confirms it."],
    ["Alternative flows", "A1: The user reports the same item again and is told that a report already exists."],
    ["Exceptions", "E1: The item no longer exists."],
    ["Business rules", "BR-13: one report per reporter per item. Reporting a conversation shares it with the moderators, and the report sheet says so (BR-15)."],
  ]);

  b.section("System Sequence Diagram (Analysis Level)");
  b.p("A system sequence diagram shows one actor and the whole system as a single lifeline, with the events the actor sends and the answers of the system. [[f:ssd]] gives an overview of the three roles. [[f:ssdcust]], [[f:ssdowner]] and [[f:ssdadmin]] then show the important use cases of each role in detail. Their internal objects appear in the design sequence diagrams of Section 3.5.");
  b.fig("ssd", "sequence_ssd.png", "System sequence diagram of Khojlo: overview of the three roles", { landscape: false });
  b.p("The overview starts with the customer, who logs in, searches, views a business, submits a review and sends a message. The business owner registers a business, creates an offer and replies to a message. The administrator opens the reports, resolves a report and verifies a business. Every event is answered by the system with the data or the confirmation shown in the figure.");
  b.fig("ssdcust", "ssd_customer.png", "System sequence diagram of the customer: search, compare and review a business", { landscape: false });
  b.p("In [[f:ssdcust]] the customer logs in and receives a session token. The system returns the search results with new businesses first, then a side-by-side comparison of the chosen businesses and the details of one business with its offers and reviews. When the customer submits a review the system answers in one of three ways: a validation error when the rating or the text is invalid, a refusal when the customer owns the business or has already reviewed it, or the published review with the new average rating.");
  b.fig("ssdowner", "ssd_owner.png", "System sequence diagram of the business owner: register, verify and promote a business", { landscape: false });
  b.p("In [[f:ssdowner]] the owner registers a business. The system answers with a validation error when a required field is missing or the map pin is invalid, and otherwise lists the business with its verification status. The owner then sends the storefront photo and the system runs the four checks and returns whether they passed or what is still missing. The owner creates an offer, which the system rejects when the end date is before the start date and saves otherwise, and replies to a customer message, which the system delivers.");
  b.fig("ssdadmin", "ssd_admin.png", "System sequence diagram of the administrator: resolve a report and decide a verification", { landscape: false });
  b.p("In [[f:ssdadmin]] the administrator opens the queue of reports and flags and resolves a report: the content is removed or the account suspended, or the report is dismissed. The administrator then reviews a business with its open reports and flags and decides the verification: approve (the status becomes Verified), or reject or ask for more information (the status becomes Rejected or Needs info and the note is saved). The owner is notified of the decision, and the administrator can view the audit log of all decisions.");

  b.section("Non-Functional Requirements");
  b.p("Non-functional requirements state the quality attributes of the system. They are specific and measurable, and [[t:nfr]] summarises them; the subsections explain each category.");
  b.table("nfr", "Non-functional requirements of Khojlo", [900, 1500, 6626], ["ID", "Category", "Requirement"], [
    ["USE-1", "Usability", "Users shall reach a business search from the home screen in at most three interactions."],
    ["USE-2", "Usability", "The user interface shall be consistent across the mobile and web platforms."],
    ["USE-3", "Usability", "The system shall show a clear validation message whenever the user enters invalid data."],
    ["USE-4", "Usability", "Business details shall open from a search result with a single tap."],
    ["USE-5", "Usability", "The AI chatbot shall always be reachable from the main navigation."],
    ["USE-6", "Usability", "A new user shall complete account registration within 2 minutes under normal conditions."],
    ["PER-1", "Performance", "95% of application pages shall load completely within 4 seconds over a 20 Mbps or faster connection."],
    ["PER-2", "Performance", "The system shall return search results within 3 seconds for 95% of requests."],
    ["PER-3", "Performance", "Business profile details shall be displayed within 2 seconds of selection."],
    ["PER-4", "Performance", "The AI chatbot shall respond within 5 seconds for 90% of questions."],
    ["PER-5", "Performance", "The system shall support at least 200 concurrent users without significant degradation."],
    ["PER-6", "Performance", "A chat message shall reach a recipient who has the app open within 2 seconds for 90% of messages."],
    ["REL-1", "Reliability", "The system shall maintain data integrity during all create, update and delete operations."],
    ["REL-2", "Reliability", "The system shall recover automatically from temporary server failures without losing stored data."],
    ["REL-3", "Reliability", "The system shall successfully process at least 99% of valid user requests."],
    ["REL-4", "Reliability", "Reviews, ratings, messages and business information shall persist across system restarts."],
    ["REL-5", "Reliability", "A message sent to an offline recipient shall be stored and shown when the recipient next opens the app."],
    ["SEC-1", "Security", "Passwords shall be stored only as one-way bcrypt hashes and never be readable."],
    ["SEC-2", "Security", "Only a business's owner shall modify its profile; administrators act on businesses only through the audited admin functions."],
    ["SEC-3", "Security", "Administrative functions shall be accessible only to authorised administrators."],
    ["SEC-4", "Security", "All client-server communication shall use HTTPS, and real-time features shall use secure WebSockets (WSS)."],
    ["SEC-5", "Security", "A conversation's messages shall be accessible only to its participants, unless a participant reports the conversation."],
    ["SEC-6", "Security", "Suspended and banned accounts shall be refused at sign-in and on every request."],
    ["SEC-7", "Security", "The system shall collect only the personal data a feature needs; the device location shall be used only for the request it was sent with."],
    ["SEC-8", "Security", "Deleting an account shall remove the user's personal data immediately, and the user's sessions shall stop working."],
    ["SEC-9", "Security", "After five wrong passwords for an email from one address, sign-in for that email and address shall be refused for 15 minutes, even with the right password, without revealing whether the email has an account."],
    ["SCA-1", "Scalability", "New business categories shall be addable without major modification."],
    ["SCA-2", "Scalability", "The system shall support expansion to additional cities and regions."],
    ["SCA-3", "Scalability", "The database shall support growth in users, businesses, reviews, ratings and messages without significant performance degradation."],
  ], { size: 19 });

  b.sub3("Reliability");
  b.p("Reliability requirements describe how dependable the system is when it is used. A failure is any valid request that the system does not process successfully, for example a review that is lost or a message that is not delivered. The target for valid requests is 99% (REL-3), and stored data must survive restarts (REL-4). Failures of external services such as push delivery are recovered by retrying: a push token that the provider reports as invalid is forgotten, and a message that could not be pushed stays in the conversation until the recipient opens it (REL-5).");
  b.sub3("Usability");
  b.p("Usability requirements keep the application easy to learn and use. The most frequent task, finding a business, is limited to three interactions from the home screen (USE-1), details open with one tap (USE-4), and every validation error is explained in words (USE-3). Registration is short so that a new user finishes within two minutes (USE-6).");
  b.sub3("Performance");
  b.p("Performance requirements give response-time and capacity targets that can be measured. Search and profile pages must respond within 3 and 2 seconds (PER-2, PER-3), chat delivery within 2 seconds for 90% of messages (PER-6) and chatbot answers within 5 seconds for 90% of questions (PER-4). The system is designed for at least 200 concurrent users (PER-5).");
  b.sub3("Security");
  b.p("Security requirements say what must be protected and from whom. Passwords must not be recoverable (SEC-1), the admin functions and private conversations are closed to other users (SEC-3, SEC-5), banned users cannot use the system (SEC-6), guessing passwords is throttled (SEC-9), and users control their own data (SEC-7, SEC-8). The techniques that satisfy these requirements are described in Section 4.4.");
  b.sub3("Scalability");
  b.p("Scalability requirements prepare the system for growth. Categories are rows in a table and not program code (SCA-1), and the data model does not depend on a city, so another city needs only new data (SCA-2).");

  b.section("External Interface Requirements");
  b.p("This section describes how the system communicates with its users, with other software and with hardware.");
  b.sub3("User Interface Requirements");
  b.p("The application follows Material design in Flutter and has five tabs on a floating bottom bar: Home, Explore, Map, Chat and Business. Every screen uses the same colours, icon set and button styles, validation messages appear next to the field that caused them, and the app explains why it needs the location before the device asks for permission. Screens adapt to phone sizes and to the browser window. The mock-ups prepared with Figma communicate the requirements but are not the final screens. The final screens are shown in Section 4.6.");
  b.sub3("Software Interfaces");
  b.p("The mobile and web client talks to the FastAPI backend through REST endpoints under /api/v1 and a WebSocket at /ws. The backend uses PostgreSQL 14 or later through SQLAlchemy 2, verifies Google identity tokens, sends email through an SMTP server, sends push messages through the Firebase Cloud Messaging HTTP API, looks up addresses with Photon and Nominatim, requests routes from OpenRouteService, and calls the language-model API for the chatbot. The client loads vector map tiles from OpenFreeMap.");
  b.sub3("Hardware Interfaces");
  b.p("The system runs on Android 10 or later and on current versions of Chrome, Firefox, Edge and Safari. The application uses the device camera to take the storefront photo and to attach photos, the location sensor for nearby businesses and distance, and the network interface. No special hardware is needed on the server beyond a Linux host.");
  b.sub3("Communications Interfaces");
  b.p("All client-server traffic uses HTTPS and live chat uses WSS in deployment. One-time codes for email verification and password reset are sent by email. Push notifications are sent through Firebase Cloud Messaging when a notifiable event occurs, for example a new review, an offer from a saved business, a new message to a recipient who is not in the app, or a moderation decision. Users can turn each type of notification off, except notices about moderation decisions.");
};
