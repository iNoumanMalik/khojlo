# Khojlo Documentation

| Folder | Contents |
|---|---|
| [requirements/](requirements/) | The formal documents: Feasibility Report, SRS and SDD (PDFs as submitted), the editable SRS (v1.7) and the documentation review. |
| [design/](design/) | The visual design: the Claude Design bundle, the HTML mockup, and the design notes. |
| [brand/](brand/) | The logo and its files: the K-window mark, logos, app icons, favicons and banners, and which file the app uses where. Start with [brand/README.md](brand/README.md). |
| [development_roadmap/](development_roadmap/) | The implementation plan for the 30%, 60% and 100% evaluations, and one plan / implementation record per module. |
| [demo_guide.md](demo_guide.md) | How to show each feature on the seeded demo data, with the demo accounts. |
| [launch_plan.md](launch_plan.md) | What's next: hosting, the app stores, the rest of trust and safety, growth and earning money. |
| [team_setup.md](team_setup.md) | What to share privately with a teammate after they clone the project (`.env` values, key files). |

## Which document wins

When two sources disagree:

1. **Requirements** (`requirements/`) decide *what* the system does. If the code and the SRS differ, one of them is wrong; record it in [requirements/document_review.md](requirements/document_review.md) and fix it.
2. **The design bundle** (`design/Khojlo App.dc.html`) decides how screens look and the navigation: a floating 5-tab dock, Home · Explore · Map · Chat · Business. It overrides the prose notes in `design/modules_layout.md` and `design/ui_design_direction.md`.
3. **Module records** (`development_roadmap/moduleN_*.md`) describe what was actually built, the decisions behind it, and how it was tested.

## Design files

| File | What it is |
|---|---|
| [design/Khojlo App.dc.html](design/Khojlo%20App.dc.html) | Claude Design bundle with the app screens. Open it in a browser. |
| [design/khojlo-mockup/index.html](design/khojlo-mockup/index.html) | Standalone HTML mockup of the mobile app. |
| [design/theme.md](design/theme.md) | Colour palette and fonts. |
| [design/ui_design_direction.md](design/ui_design_direction.md) | The design prompt: overall direction, motion and micro-interactions. |
| [design/modules_layout.md](design/modules_layout.md) | Information architecture and screen layouts per module. |

## Module records

| Module | Record |
|---|---|
| 4. Search, Filtering and Comparison | [module4_search_filter_compare_plan.md](development_roadmap/module4_search_filter_compare_plan.md) |
| 5. Reviews and Ratings | [module5_reviews_ratings_plan.md](development_roadmap/module5_reviews_ratings_plan.md) |
| 6. Maps and Location | [module6_maps_location_plan.md](development_roadmap/module6_maps_location_plan.md) |
| 7. AI Chatbot "Kai" (RAG) | [module7_kai_plan.md](development_roadmap/module7_kai_plan.md) (built, 6 Dec 2026: general Kai, business Kai, owner notes, eval; defense prep left) |
| 8. Admin and Moderation | [module8_admin_moderation_plan.md](development_roadmap/module8_admin_moderation_plan.md) |
| 8. Trust and Safety (Module 8 at 100%) | [module8_trust_safety_plan.md](development_roadmap/module8_trust_safety_plan.md) (first part, R1, built 10 Dec 2026: brand look-alikes held, Urdu-aware rules, trust-weighted ratings, review rings, chat safety tip, red-team eval; next: proof of visit, honest "New", appeals) |
| 9. Chat and Messaging, with push notifications (Module 3) | [module9_chat_and_push_plan.md](development_roadmap/module9_chat_and_push_plan.md) (includes the Firebase setup steps) · how it works: [module9_how_it_works.md](development_roadmap/module9_how_it_works.md) |
| 10. AI Personalization and Recommendation | [module10_personalization_plan.md](development_roadmap/module10_personalization_plan.md) (built, 8 and 9 Dec 2026: ranked feed with reasons, "not interested", "Why am I seeing this?", fairness for new businesses, time of day, search tie-break, admin card, offline eval) |
| Photos, categories, contact and profile (between Modules 4 and 5) | [polish_photos_categories_profile.md](development_roadmap/polish_photos_categories_profile.md) |
| Privacy consent and account deletion (Module 1) | [privacy_consent_and_account_deletion.md](development_roadmap/privacy_consent_and_account_deletion.md) |
| Quick fixes before the 100% evaluation (sign-in throttling, `SECRET_KEY` guard, customer-to-owner upgrade, offline launch, business switcher) | [quick_fixes_plan.md](development_roadmap/quick_fixes_plan.md) |

Modules 1–3 were built for the 30% evaluation before module records were kept; the [implementation plan](development_roadmap/implementation_plan.md) lists what they contain.
