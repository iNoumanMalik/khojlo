# Khojlo thesis: what is left to fill in or re-verify

File: `Khojlo_Final_Thesis.docx` (96 pages; `Khojlo_Final_Thesis_preview.pdf` is a Word-rendered copy for quick checking).
Built by `thesis_generator/` (see the end of this file). Test numbers below were measured on 5 Dec 2026.

## 1. Placeholders you must fill

| Where | What |
|---|---|
| Table 4.2 (Section 4.3) | Chatbot accuracy, correct refusals, response time; Recommender Precision@K and Recall@K (K = 5, 10). Currently "To be recorded". |
| Table 5.7 (Section 5.1.6) | Device test cases D-1 to D-7: Actual and Result columns. |
| Table 6.1 (Section 6.1) | OB-2 and OB-5 timing (3 s search, 2 s chat) are marked "timing to be recorded"; OB-6 and OB-7 follow Table 4.2. |
| Figures 4.1 to 4.12 (Section 4.6) | 12 dashed "[Insert screenshot]" frames: login, home, explore, compare, business, map, chat list, chat, AI chatbot, owner dashboard, verification checklist, admin. |
| Chapter 8 | Turnitin report (insert on the page after the heading). The formatting checklist is already attached at the end. |

## 2. Modules 7 (chatbot) and 10 (recommender)

Both modules are written in the thesis as implemented (Sections 1.9, 4.3, 4.5, 4.6, Chapter 3 diagrams, Chapter 6). If the finished implementation differs from what the thesis says (pipeline, scoring parts, refusal behaviour, screens), tell Claude and the text is corrected. The only open items for these modules are the measured values in Table 4.2 and the screenshots.

## 3. `receiver_id`

Decided: no code change. The ERD, class diagram and data dictionary show `MESSAGE.receiver_id`, and the data dictionary (Table 3.8) states that the receiver is always the other participant of the conversation, so the system finds it through the conversation and does not store it as a separate column.

## 4. Numbers that came from real runs (do not change unless you re-run)

- Backend: 341 passed in about 257 s (Python 3.10.11, in-memory SQLite). Flutter: 148 passed (20 test files).
- Unit tests UT-1 to UT-12 and functional tests F1 to F20 were run on 5 Dec 2026 (`functional_run.py` in the scratchpad was used for F1 to F20). If the code changes, re-run them.
- Re-run `pytest` and `flutter test` just before submission and update Table 5.8 (tools) and Table 5.9 (per-file counts) if the numbers change.

## 5. Other things to check by eye in Word

- Pages that contain a wide diagram are landscape; text inside very large diagrams is small in print but readable zoomed.
- The contents lists are static text whose page numbers were computed from the Word-rendered PDF, so there is no need to update fields. If you edit text and the page count changes, rebuild with the generator.
- Gantt (Figure 1.1) is a plan with approximate dates; the sprint table (Table 1.3) matches it.

## Rebuilding

```
cd docs/100%_presentation_docs/thesis_generator
npm install docx          # once, inside thesis_generator/thesis
bash cycle.sh             # builds, renders through Word, computes page numbers, rebuilds
```
Output goes to `thesis_generator/out/t_B.docx`. Requires Word, Python with PyMuPDF and Pillow. The chapter text is in `thesis/ch1.js` to `ch8.js`.
