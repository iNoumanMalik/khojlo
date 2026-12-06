# Khojlo thesis in the COMSATS LaTeX template

Upload `Khojlo_Thesis_Overleaf.zip` (do not unzip it): Overleaf > New Project > Upload Project.
Settings: compiler pdfLaTeX, main document main.tex (the defaults). Click Recompile once or twice.

What was done
- styles/comsats-fyp.cls, main.tex and the logo are the department's files, unchanged
  (chapter7.tex only has the `\nocite{*}` line removed, as the video says).
- metadata/metadata.tex holds the title, session 2023--2027, the three students and the supervisor (no co-supervisor).
- sections/frontmatter.tex: executive summary, abstract and abbreviations filled in.
- sections/chapter1.tex ... chapter6.tex: the same text, tables, figures and pseudocode as the Word thesis,
  under the template's own headings. The grey guide boxes were left out, and `\hideguidelines` is on.
- references.bib: the 24 references; only the cited ones are printed, in IEEE order.
- figures/: all diagrams as JPEG (pdfLaTeX embeds JPEG directly, which makes the compile much faster than with PNG)
  and the 21 phone screenshots (ui_*.jpg). The e-mail address in the Users screenshot is blurred.

Faster compiles on the free Overleaf plan
- Menu > Compile mode > "Fast [draft]" while you only edit text; switch back to "Normal" for the final PDF.
- Do not press "Recompile from scratch" unless Overleaf asks for it: it throws away the cache.
- Work in as few recompiles as you can: write several changes, then compile once.

Measured values already in the thesis (run on 6 December 2026)
- Table 5.10 "Measured response times" (chapter5.tex): search 56 to 190 ms median, chat delivery 16 ms median.
  Produced by `bench_timing.py` against the real backend code (500 generated businesses, in-memory database).
- Device case D-3 (map and route) is filled from the screenshot "Route preview".

Still to do (Table 4.2 waits for the teammate's chatbot and recommender; Table 5.7 for the device tests)
1. Table 4.2 (chapter4.tex): chatbot and recommender results, now "To be recorded".
2. Table 5.7 (chapter5.tex): device cases D-1, D-2, D-4, D-5, D-6, D-7 (Actual and Result columns).
3. Turnitin: save the library report as figures/turnitin-report.pdf and remove the % before the
   `\includepdf` line in sections/chapter8.tex.
4. Re-run pytest and flutter test before submission; update the counts in Tables 5.8 and 5.9 if they change.
The formatting checklist is the last page automatically (`\thesischecklist` in main.tex).
