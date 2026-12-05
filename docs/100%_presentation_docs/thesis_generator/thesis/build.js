const fs = require("fs");
const path = require("path");
const { Builder, D, FONT, PORTRAIT_W, LAND_W } = require("./lib");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, BorderStyle, AlignmentType,
  Header, Footer, PageNumber, NumberFormat, ImageRun, LevelFormat, TabStopType, VerticalAlign,
} = D;

const TITLE = "Khojlo: Local Business Discovery Platform";
const STUDENTS = [
  ["Kazim Shaukat", "CIIT/SP23-BSE-024/ATD"],
  ["Sayyam Tahir", "CIIT/SP23-BSE-014/ATD"],
  ["Nouman Khan", "CIIT/SP23-BSE-012/ATD"],
];
const SUPERVISOR = "Muhammad Tariq Baloch";
const DEGREE = "Bachelor of Science in Software Engineering (2023–2027)";
const chapters = [require("./ch1"), require("./ch2"), require("./ch3"), require("./ch4"), require("./ch5"), require("./ch6"), require("./ch7"), require("./ch8")];

const outFile = process.argv[2];
const pagesFile = process.argv[3];

function buildChapters(b) { chapters.forEach(c => c(b)); b.flush(); }

// ---------- headers / footers
const runI = (t) => new TextRun({ text: t, font: FONT, italics: true, size: 22 });
function mkHeader() { return new Header({ children: [new Paragraph({ alignment: AlignmentType.LEFT, border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "7F7F7F", space: 2 } }, children: [runI(TITLE)] })] }); }
function mkFooter(width, withText) {
  return new Footer({ children: [new Paragraph({
    tabStops: [{ type: TabStopType.RIGHT, position: width }],
    border: { top: { style: BorderStyle.SINGLE, size: 4, color: "7F7F7F", space: 2 } },
    children: [runI(withText ? "Department of Computer Science" : ""), new TextRun({ children: ["\t", PageNumber.CURRENT], font: FONT, italics: true, size: 22 })],
  })] });
}
function mkPlainFooter() { return new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 22 })] })] }); }

const HP = { default: mkHeader() }, FP = { default: mkFooter(PORTRAIT_W, true) };
const HL = { default: mkHeader() }, FL = { default: mkFooter(LAND_W, true) };

function pageProps(landscape, pn) {
  const base = new Builder().props(landscape);
  if (pn) base.page.pageNumbers = pn;
  return base;
}

// ---------- front matter
function sigTable(b, items, widths) {
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const line = { style: BorderStyle.SINGLE, size: 6, color: "000000" };
  b.add(new Table({
    width: { size: PORTRAIT_W, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ children: items.map((lines, i) => new TableCell({
      width: { size: widths[i], type: WidthType.DXA },
      borders: { top: line, bottom: none, left: none, right: none },
      margins: { top: 80, left: 60, right: 60 },
      children: lines.map(l => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, children: [new TextRun({ text: l, font: FONT, size: 22 })] })),
    })) })],
  }));
}
function sigGap(b) { b.add(new Paragraph({ children: [], spacing: { before: 700, after: 0 } })); }

function frontCover(b) {
  const logo = fs.readFileSync(path.join(__dirname, "assets", "logo.jpg"));
  b.add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200, after: 120 }, children: [new ImageRun({ type: "jpg", data: logo, transformation: { width: 110, height: 110 }, altText: { title: "COMSATS logo", description: "COMSATS University Islamabad logo", name: "logo" } })] }));
  b.center("COMSATS University Islamabad", 14, { bold: true, after: 20 });
  b.center("Abbottabad, Pakistan", 12, { after: 700 });
  b.center("Khojlo", 28, { bold: true, after: 40 });
  b.center("Local Business Discovery Platform", 16, { bold: true, after: 600 });
  b.center("By", 12, { italics: true, after: 160 });
  STUDENTS.forEach(([n, r]) => b.center(`${n} ${r}`, 13, { after: 60 }));
  b.center("Supervisor", 12, { italics: true, before: 500, after: 80 });
  b.center(SUPERVISOR, 13, { bold: true, after: 500 });
  b.center(DEGREE, 13, { bold: true, after: 500 });
  b.center("The candidate confirms that the work submitted is their own and appropriate credit has been given where reference has been made to the work of others.", 11, { italics: true, after: 0 });
  b.pageBreak();
  // title page
  b.add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200, after: 120 }, children: [new ImageRun({ type: "jpg", data: logo, transformation: { width: 110, height: 110 }, altText: { title: "COMSATS logo", description: "COMSATS University Islamabad logo", name: "logo2" } })] }));
  b.center("COMSATS University Islamabad", 14, { bold: true, after: 20 });
  b.center("Abbottabad, Pakistan", 12, { after: 700 });
  b.center("Khojlo: Local Business Discovery Platform", 20, { bold: true, after: 600 });
  b.center("A project presented to", 12, { italics: true, after: 40 });
  b.center("COMSATS University Islamabad, Abbottabad Campus", 13, { bold: true, after: 300 });
  b.center("In partial fulfillment of the requirement for the degree of", 12, { italics: true, after: 80 });
  b.center(DEGREE, 13, { bold: true, after: 500 });
  b.center("By", 12, { italics: true, after: 160 });
  STUDENTS.forEach(([n, r]) => b.center(`${n} ${r}`, 13, { after: 60 }));
  b.center("December 2026", 12, { before: 500, after: 0 });
}

function frontText(b) {
  const studentsLine = STUDENTS.map(s => `${s[0].toUpperCase()} (${s[1]})`);
  // Declaration
  b.frontTitle("Declaration");
  b.p("We hereby declare that this software, neither whole nor as a part has been copied out from any source. It is further declared that we have developed this software and accompanied report entirely on the basis of our personal efforts. If any part of this project is proved to be copied out from any source or found to be reproduction of some other, we will stand by the consequences. No portion of the work presented has been submitted of any application for any other degree or qualification of this or any other university or institute of learning.");
  sigGap(b);
  sigTable(b, STUDENTS.map(s => [s[0], s[1]]), [3009, 3009, 3008]);
  b.pageBreak();
  // Certificate
  b.frontTitle("Certificate of Approval");
  b.p(`It is to certify that the final year project of BS (SE) “Khojlo: Local Business Discovery Platform” was developed by ${studentsLine[0]}, ${studentsLine[1]} and ${studentsLine[2]} under the supervision of “${SUPERVISOR.toUpperCase()}” and that in their opinion; it is fully adequate, in scope and quality for the degree of Bachelor of Science in Software Engineering.`);
  sigGap(b);
  sigTable(b, [["Supervisor", SUPERVISOR]], [PORTRAIT_W / 2]);
  sigGap(b);
  sigTable(b, [["External Examiner"]], [PORTRAIT_W / 2]);
  sigGap(b);
  sigTable(b, [["Head of Department", "(Department of Computer Science)"]], [PORTRAIT_W / 2]);
  b.pageBreak();
  // Executive summary
  b.frontTitle("Executive Summary");
  b.ps(
    "Customers who look for a nearby shop, cafe, salon or workshop find mostly the same few well-known names, while the small, newly opened and value-driven businesses in their own area stay hidden. Search results on the common platforms are ordered by popularity and by the number of reviews, which a new business cannot have yet. Customers also cannot easily tell a trustworthy listing from a fake one, and they have no simple way to compare businesses or to ask a question before they visit.",
    "General-purpose map services, social media pages and directories do not solve this. Their ranking favours businesses that are already popular, their verification is manual or paid, their reviews and listings are open to spam and scams, and they offer little direct and private communication between a customer and a business.",
    "Khojlo is a cross-platform mobile application with a FastAPI backend and a PostgreSQL database that closes this gap. It ranks a newly opened business above an older one of the same relevance, lets customers search, filter and compare businesses, shows them on an OpenStreetMap-based map with a route, and gives the Verified badge automatically when a business passes four checks. Customers and owners talk in real time and receive push notifications, administrators review the cases that the rules cannot decide with a full audit log, and rule-based flags help to find spam and scams without hiding anything automatically. The system is divided into ten modules, including an AI chatbot that answers only from the platform's own data and a content-based recommender. It is built with Flutter, FastAPI, PostgreSQL, Firebase Cloud Messaging and the Claude language model.",
    "The result is a platform that gives new local businesses a fair chance of being found, helps customers to choose with confidence and gives administrators the tools to keep the content trustworthy. The core of the system is covered by 341 passing automated backend tests and 148 passing application tests."
  );
  b.pageBreak();
  // Abstract
  b.frontTitle("Abstract");
  b.p("Local businesses depend on being found by nearby customers, and customers depend on finding businesses they can trust. The existing platforms, such as map services, social media pages and directories, rank businesses by popularity and review count, and they rely on manual or paid verification. As a result, new and small businesses remain invisible, and fake reviews, scams and spam listings are hard for customers to spot. This project targets two challenges: the unfair ranking against newly opened businesses and the lack of trust in listings and reviews. The unmet need is a discovery platform that treats new and value-driven businesses fairly and verifies and moderates content in a transparent way. Our objective is to build Khojlo, a Flutter application with a FastAPI and PostgreSQL backend, that shows new businesses first, lets customers search, filter and compare businesses, and delivers messages and notifications in real time. We also aim to verify a business automatically when it passes four checks and to send only the doubtful cases to an administrator with an audit trail. A third objective is to add an AI chatbot that answers only from stored platform data and a content-based recommender that suggests businesses from each user's interests and activity. The system was designed with object-oriented analysis and built in Agile Scrum sprints, and its logic is tested by automated backend and application tests. Khojlo gives local businesses a fair chance of being discovered and gives customers a trustworthy way to choose where to go.");
  b.pageBreak();
  // Acknowledgement
  b.frontTitle("Acknowledgement");
  b.ps(
    "All praise is to Almighty Allah who bestowed upon us a minute portion of His boundless knowledge by virtue of which we were able to accomplish this challenging task.",
    `We are greatly indebted to our project supervisor “${SUPERVISOR}”. Without his personal supervision, advice and valuable guidance, completion of this project would have been doubtful. We are deeply indebted to him for his encouragement and continual help during this work.`,
    "We are also thankful to our parents and family who have been a constant source of encouragement for us and brought us the values of honesty and hard work."
  );
  sigGap(b);
  sigTable(b, STUDENTS.map(s => [s[0], s[1]]), [3009, 3009, 3008]);
  b.pageBreak();
  // Abbreviations
  b.frontTitle("Abbreviations");
  b.p("The abbreviations used in this thesis are listed below in alphabetical order.", { align: AlignmentType.LEFT });
  const abbr = [
    ["AI", "Artificial Intelligence"], ["API", "Application Programming Interface"], ["APK", "Android Package"], ["BR", "Business Rule"],
    ["DFD", "Data Flow Diagram"], ["ERD", "Entity Relationship Diagram"], ["FCM", "Firebase Cloud Messaging"], ["FR", "Functional Requirement"],
    ["FYP", "Final Year Project"], ["HTTPS", "Hypertext Transfer Protocol Secure"], ["JWT", "JSON Web Token"], ["NFR", "Non-Functional Requirement"],
    ["ORM", "Object-Relational Mapping"], ["OSM", "OpenStreetMap"], ["OTP", "One-Time Password"], ["RAG", "Retrieval-Augmented Generation"],
    ["REST", "Representational State Transfer"], ["SDD", "Software Design Description"], ["SMTP", "Simple Mail Transfer Protocol"], ["SRS", "Software Requirements Specification"],
    ["SSD", "System Sequence Diagram"], ["TLS", "Transport Layer Security"], ["UC", "Use Case"], ["UI", "User Interface"],
    ["UML", "Unified Modeling Language"], ["WSS", "WebSocket Secure"],
  ];
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  b.add(new Table({
    width: { size: PORTRAIT_W, type: WidthType.DXA }, columnWidths: [1500, PORTRAIT_W - 1500],
    rows: abbr.map(([a, f]) => new TableRow({ cantSplit: true, children: [
      new TableCell({ width: { size: 1500, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none }, children: [new Paragraph({ spacing: { after: 60 }, children: [new TextRun({ text: a, font: FONT, bold: true, size: 24 })] })] }),
      new TableCell({ width: { size: PORTRAIT_W - 1500, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none }, children: [new Paragraph({ spacing: { after: 60 }, children: [new TextRun({ text: f, font: FONT, size: 24 })] })] }),
    ] })),
  }));
}

function frontLists(b, meta, pages) {
  b.pageBreak();
  b.frontTitle("Table of Contents");
  meta.toc.forEach(e => {
    const ind = e.level === 0 ? 0 : e.level === 1 ? 360 : 900;
    b.leaderLine(e.text, pages[e.text], ind, { bold: e.level === 0, before: e.level === 0 ? 100 : 0, right: 700 });
  });
  b.pageBreak();
  b.frontTitle("List of Figures");
  meta.figs.forEach(f => b.leaderLine(`${f.label}: ${f.caption}`, pages[f.label], 0, { right: 700 }));
  b.pageBreak();
  b.frontTitle("List of Tables");
  meta.tabs.forEach(t => b.leaderLine(`${t.label}: ${t.caption}`, pages[t.label], 0, { right: 700 }));
}

function build() {
  // Pass 1: collect numbering, headings, figure and table lists
  const b1 = new Builder();
  b1.curHeaders = HP; b1.curFooters = FP;
  buildChapters(b1);
  const meta = { toc: b1.toc, figs: b1.figs, tabs: b1.tabs };
  const pages = pagesFile && fs.existsSync(pagesFile) ? JSON.parse(fs.readFileSync(pagesFile, "utf8")) : {};

  // Pass 2: the real document
  const b = new Builder(b1.newReg, pages);
  const roman = (start) => ({ formatType: NumberFormat.LOWER_ROMAN, ...(start ? { start } : {}) });
  // section 1: cover + title page (no header or footer), numbered i and ii
  b.curProps = pageProps(false, roman(1)); b.curKind = "portrait";
  b.curHeaders = undefined; b.curFooters = undefined;
  frontCover(b);
  b.flush();
  // section 2: declaration ... list of tables (roman page numbers, no header)
  b.curProps = pageProps(false, roman());
  b.curFooters = { default: mkPlainFooter() };
  frontText(b);
  frontLists(b, meta, pages);
  b.flush();
  // chapters: arabic numbers from 1, header and footer from Chapter 1
  b.curProps = pageProps(false, { start: 1, formatType: NumberFormat.DECIMAL });
  b.curHeaders = HP; b.curFooters = FP;
  const orig = b.startSection.bind(b);
  b.startSection = (kind, props) => {
    orig(kind, props);
    b.curHeaders = kind === "landscape" ? HL : HP;
    b.curFooters = kind === "landscape" ? FL : FP;
  };
  buildChapters(b);

  const heading = (size, bold = true) => ({ run: { font: FONT, size, bold, color: "000000" }, paragraph: { keepNext: true, spacing: { before: 0, after: 0 } } });
  const doc = new Document({
    creator: "Khojlo project team", title: TITLE, description: "Final thesis",
    styles: {
      default: { document: { run: { font: FONT, size: 24 }, paragraph: { spacing: { line: 276 } } } },
      paragraphStyles: [
        { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(36), paragraph: { keepNext: true, outlineLevel: 0 } },
        { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(28), paragraph: { keepNext: true, outlineLevel: 1 } },
        { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(26), paragraph: { keepNext: true, outlineLevel: 2 } },
      ],
    },
    numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] }] },
    sections: b.sections,
  });
  Packer.toBuffer(doc).then(buf => {
    fs.writeFileSync(outFile, buf);
    fs.writeFileSync(outFile + ".meta.json", JSON.stringify({ ...meta, citeOrder: b.citeOrder }, null, 1));
    console.log("written", outFile, buf.length, "bytes; sections:", b.sections.length, "figs", b.figs.length, "tabs", b.tabs.length);
  });
}
build();
