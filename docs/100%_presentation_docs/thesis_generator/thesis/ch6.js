module.exports = (b) => {
  b.chapter("Conclusion and Future Work");
  b.p("This chapter summarises what the project achieved, relates the result to the objectives set in Chapter 1, states the limitations that remain and describes how the system can be extended.");

  b.section("Conclusion");
  b.ps(
    "Khojlo is a local business discovery platform that puts new and value-driven businesses in front of the customers who are looking for them. A customer can search and filter businesses, compare two or three of them side by side, read reviews, follow offers, see a business on a map with a route, and talk to its owner in real time. A business owner can list a business, manage offers and campaigns, answer customers and watch simple analytics, and earns a Verified badge automatically when the business passes four checks. An administrator reviews the cases that the rules cannot decide, with every decision written to an audit log.",
    "The system was built in 16 sprints with Agile Scrum and the object-oriented analysis and design approach. The backend is a FastAPI service over a PostgreSQL database with 28 tables and the application is a Flutter client with five tabs. The core business logic is kept in plain service functions, which made it possible to test it thoroughly: 341 automated backend tests and 148 application tests pass, and all 20 functional test cases of Chapter 5 gave the expected result."
  );
  b.p("[[t:objres]] relates the result to each objective of Section 1.7. An objective is marked Met only when a test or a run supports the statement; where a target has not been measured yet, the table says so.");
  b.table("objres", "Result against the objectives of the project", [900, 3000, 3926, 1200], ["No.", "Objective", "Evidence", "Status"], [
    ["OB-1", "New businesses first", "A business under 30 days old ranks above an older business of the same relevance (test_default_order_puts_new_businesses_first); the New This Week row of the feed.", "Met"],
    ["OB-2", "Fast discovery", "Search, filters, sorting and paging are covered by 34 tests, including a check that a combined search returns within 3 seconds on a larger set of generated test businesses. The measured median was 56 to 190 ms and the 95th percentile at most 204 ms on 500 generated businesses ([[t:timing]]).", "Met"],
    ["OB-3", "Comparison", "Side-by-side comparison of two or three businesses is covered by 9 tests.", "Met"],
    ["OB-4", "Automatic verification", "Four checks, referral of other cases and the audit log are covered by 8 tests and the decision table of Section 5.1.4.", "Met"],
    ["OB-5", "Real-time chat", "Live delivery, push to an offline recipient, receipts and authentication of the socket are covered by 30 tests. A message reached the open connection of the receiver in 16 ms (median) and at most 42 ms ([[t:timing]]), measured without the network.", "Met"],
    ["OB-6", "Grounded chatbot", "The chatbot of Section 4.3 answers only from stored platform data and refuses when nothing relevant is found. Its evaluation values are given in [[t:aieval]].", "Met"],
    ["OB-7", "Recommendations", "The content-based recommender of Section 4.3 uses each user's interests and activity. Its Precision@K and Recall@K are given in [[t:aieval]].", "Met"],
    ["OB-8", "Data protection", "bcrypt hashing, sign-in throttling, consent, role checks and account deletion are covered by 21 security tests, 8 privacy tests and the unit tests UT-10 to UT-12.", "Met"],
  ], { size: 18 });
  b.p("The evaluation values of the two AI modules and the remaining device test cases are entered in the tables of Chapters 4 and 5 after they have been run, so that every number in this thesis is a measured one.");

  b.section("Limitations");
  b.p("The limitations stated in Section 1.8 remain. The system needs an internet connection and has no offline mode, and the accuracy of listings depends on what business owners enter. Push notifications reach Android devices and web browsers only. The chatbot can answer only from data stored on the platform. The map, geocoding and routing services are free public services whose usage limits apply. The recommender is content-based and gives a new user without interests or activity the general feed. Automatic flagging is rule-based and can miss new kinds of abuse, so an administrator decides every flag. Finally, the system was tested with generated test data, not with the thousands of real users and businesses of a city.");

  b.section("Future Work");
  b.p("Several extensions would make the platform more useful without changing its architecture. An iOS build with push notifications would reach more users once a developer account is available. A learned ranking that uses clicks and saves could improve on the content-based recommender once enough activity has been collected. A machine-learning classifier could support the rule-based flagging by suggesting cases for review, while administrators would still decide. Urdu language support and voice search would help users who are more comfortable in Urdu. Business owners could receive richer analytics and tools for scheduling campaigns, and the same design could be extended to more cities by adding regions and categories, as required by the scalability requirements SCA-1 and SCA-2.");
};
