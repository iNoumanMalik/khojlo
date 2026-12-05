module.exports = (b) => {
  const { Paragraph, TextRun, AlignmentType, Table, TableRow, TableCell, WidthType, BorderStyle, ShadingType } = require("./lib").D;
  const { FONT, PORTRAIT_W } = require("./lib");
  b.chapter("Plagiarism Report");
  b.p("This chapter attaches the plagiarism report of this thesis, which was generated with Turnitin as required by the department. The similarity index and the report are inserted here after the final submission to the plagiarism check.");
  b.table("plag", null, [PORTRAIT_W], null, [[["", "", "", "", "[Insert Turnitin plagiarism report here]", "", "", "", ""]]], { size: 22 });

  // ---- formatting checklist, attached at the end of the thesis
  b.pageBreak();
  b.center("COMSATS University Islamabad, Abbottabad Campus", 12, { bold: true, after: 20 });
  b.center("Department of Computer Science", 12, { bold: true, after: 60 });
  b.frontTitle("Guidelines for Thesis Formatting");
  const items = [
    "Normal text font: 12 and Times New Roman", "Line spacing between normal text is 1.15", "References (if required)", "References calling in text",
    "Caption format (size: 11, font: italic)", "Figure numbering and caption (below the figure)", "Figure numbering calling in text", "Equation number",
    "Equation numbering calling in text", "Table numbering and caption (on top of the table)", "Table calling in text", "Ctrl+F and check for double spaces",
    "Figures on top of text", "Line spaces between figures and text", "Line spaces between equations and text", "Figures and tables should lie inside the page margin",
    "Figures should be clearly visible", "Equations formatting should be consistent", "No bullet list, proper sentences, only used bullets when needed", "No unnecessary capitalization",
    "Consistent heading size and bullets", "Header and footer start from Chapter 1 (size: 11 and italic)", "“Project Title” in header and “Department of Computer Science” in footer", "Layout margin should be normal",
    "Heading numbering up to the 3rd level; use bullets for the 4th and onwards", "At least one sentence of explanation after every heading",
    "Format of title page headings is: size 14, underline, bold, all caps and center aligned, such as TABLE OF CONTENTS", "Format of chapter name heading is: size 18 and bold",
    "Heading 1 size: 14 and bold; Heading 2 size: 13 and bold; Heading 3 size: 12 and bold", "Proper indent should be used with headings and text",
  ];
  b.center("Each guideline is marked Clear or Not Clear by the supervisor and by the committee.", 11, { italics: true, after: 80 });
  b.table("chk", null, [600, 6026, 1200, 1200], ["S. No.", "Guidelines", "Supervisor", "Committee"],
    items.map((t, i) => [String(i + 1), t, "", ""]), { size: 17, pad: 10 });
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const line = { style: BorderStyle.SINGLE, size: 6, color: "000000" };
  b.add(new Table({ width: { size: PORTRAIT_W, type: WidthType.DXA }, columnWidths: [3600, 1826, 3600], rows: [new TableRow({ children: [
    new TableCell({ width: { size: 3600, type: WidthType.DXA }, borders: { top: line, bottom: none, left: none, right: none }, children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Supervisor Sign", font: FONT, size: 22 })] })] }),
    new TableCell({ width: { size: 1826, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none }, children: [new Paragraph("")] }),
    new TableCell({ width: { size: 3600, type: WidthType.DXA }, borders: { top: line, bottom: none, left: none, right: none }, children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Committee Sign", font: FONT, size: 22 })] })] }),
  ] })] }));
};
