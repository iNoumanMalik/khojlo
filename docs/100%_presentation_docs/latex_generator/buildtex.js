// Builds the Overleaf project: template files + Khojlo content.
// usage: node buildtex.js <template_dir> <out_dir>
const fs = require("fs");
const path = require("path");
const { TexBuilder } = require("./tex_lib");

const TPL = process.argv[2], OUT = process.argv[3];
const CITE = { 1: "wiegers2013", 2: "pressman2020", 3: "sommerville2016", 4: "lewis2020rag", 5: "fielding2000", 6: "lops2011", 7: "ricci2015", 8: "scrum2020", 9: "gamma1994", 10: "larman2004", 11: "iso29148", 12: "rfc7519", 13: "provos1999", 14: "fastapi", 15: "postgresql", 16: "flutter", 17: "fcm", 18: "maplibre", 19: "osm", 20: "ors", 21: "claude", 22: "gmaps", 23: "gsignin", 24: "rfc5321" };

function copyDir(src, dst) {
  fs.mkdirSync(dst, { recursive: true });
  for (const f of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, f.name), d = path.join(dst, f.name);
    if (f.isDirectory()) copyDir(s, d); else fs.copyFileSync(s, d);
  }
}
copyDir(TPL, OUT);
fs.mkdirSync(path.join(OUT, "sections"), { recursive: true });

// ---------------- chapters 1-6 from the same content files as the Word thesis
const figFiles = new Set(); const labels = new Set(); const refs = new Set(); const cited = new Set();
const note = (s) => `%% ${s}\n`;
for (let i = 1; i <= 6; i++) {
  const b = new TexBuilder({ citeKeys: CITE, chap: i - 1 });
  require(`../thesis_generator/thesis/ch${i}.js`)(b);
  b.figFiles.forEach(f => figFiles.add(f)); b.labels.forEach(l => labels.add(l)); b.refs.forEach(r => refs.add(r)); b.citeOrder.forEach(c => cited.add(c));
  let head = note(`Chapter ${i} -- generated from the Khojlo thesis text. Edit freely in Overleaf.`);
  if (i === 4) head += note("User interface figures: upload each screenshot to figures/ and replace \\shotframe in a figure by\n%% \\includegraphics[width=\\linewidth,height=6cm,keepaspectratio]{your-screenshot.png}");
  fs.writeFileSync(path.join(OUT, "sections", `chapter${i}.tex`), head + b.text() + "\n");
}
// figures
fs.mkdirSync(path.join(OUT, "figures"), { recursive: true });
figFiles.forEach(f => fs.copyFileSync(f, path.join(OUT, "figures", path.basename(f))));

// ---------------- chapter 7: the template file without \nocite{*}
let c7 = fs.readFileSync(path.join(TPL, "sections", "chapter7.tex"), "utf8");
c7 = c7.replace(/\\nocite\{\*\}[^\n]*\n/, "");
fs.writeFileSync(path.join(OUT, "sections", "chapter7.tex"), c7);

// ---------------- chapter 8: Turnitin report
fs.writeFileSync(path.join(OUT, "sections", "chapter8.tex"),
`\\chapter{Plagiarism Report}\\label{ch:plagiarism}

This chapter contains the official Turnitin similarity report of this thesis,
verified by the COMSATS library staff.

%% Save the report as figures/turnitin-report.pdf, then remove the % at the start of the next line:
%% \\includepdf[pages=-, scale=0.92, pagecommand={\\thispagestyle{fyp}}]{turnitin-report.pdf}
`);

// ---------------- metadata
fs.writeFileSync(path.join(OUT, "metadata", "metadata.tex"),
`%% =====================================================================
%%  PROJECT DETAILS -- used automatically on the title pages, approval
%%  page and signatures.
%% =====================================================================
\\projecttitle{Khojlo: Local Business Discovery Platform}
\\degree{Bachelor of Science in Software Engineering}   % or Computer Science
\\degreeshort{BS (SE)}                                   % or BS (CS)
\\session{2023--2027}

\\addstudent{Kazim Shaukat}{CIIT/SP23-BSE-024/ATD}
\\addstudent{Sayyam Tahir}{CIIT/SP23-BSE-014/ATD}
\\addstudent{Nouman Khan}{CIIT/SP23-BSE-012/ATD}

\\supervisor{Muhammad Tariq Baloch}
\\cosupervisor{}                                         % no co-supervisor
`);

// ---------------- preamble: extra packages only (the class file is not touched)
fs.writeFileSync(path.join(OUT, "styles", "preamble.tex"),
`%% =====================================================================
%%  PREAMBLE -- extra packages
%%  The department formatting (fonts, spacing, headings, captions,
%%  page numbering, checklist) is in styles/comsats-fyp.cls -- do NOT edit it.
%% =====================================================================
%% The document class is loaded in main.tex.

%% Extra packages used by the Khojlo report
\\usepackage{pdflscape}      % wide diagrams are placed on landscape pages
\\emergencystretch=3em       % avoids overfull lines with long identifiers

%% Frame used as a placeholder for a screenshot (replace it with \\includegraphics)
\\newcommand\\shotframe{\\setlength{\\fboxsep}{0pt}\\fbox{\\parbox[c][5.5cm][c]{0.86\\linewidth}{\\centering\\small [Insert screenshot]}}}

%% The grey "Guideline" boxes contain instructions and examples.
%% They are not used in this report; this hides any that remain.
\\hideguidelines
`);

// ---------------- front matter: template text with our content
let fm = fs.readFileSync(path.join(TPL, "sections", "frontmatter.tex"), "utf8");
const execSummary = [
  "Customers who look for a nearby shop, cafe, salon or workshop find mostly the same few well-known names, while the small, newly opened and value-driven businesses in their own area stay hidden. Search results on the common platforms are ordered by popularity and by the number of reviews, which a new business cannot have yet. Customers also cannot easily tell a trustworthy listing from a fake one, and they have no simple way to compare businesses or to ask a question before they visit.",
  "General-purpose map services, social media pages and directories do not solve this. Their ranking favours businesses that are already popular, their verification is manual or paid, their reviews and listings are open to spam and scams, and they offer little direct and private communication between a customer and a business.",
  "Khojlo is a cross-platform mobile application with a FastAPI backend and a PostgreSQL database that closes this gap. It ranks a newly opened business above an older one of the same relevance, lets customers search, filter and compare businesses, shows them on an OpenStreetMap-based map with a route, and gives the Verified badge automatically when a business passes four checks. Customers and owners talk in real time and receive push notifications, administrators review the cases that the rules cannot decide with a full audit log, and rule-based flags help to find spam and scams without hiding anything automatically. The system is divided into ten modules, including an AI chatbot that answers only from the platform's own data and a content-based recommender. It is built with Flutter, FastAPI, PostgreSQL, Firebase Cloud Messaging and the Claude language model.",
  "The result is a platform that gives new local businesses a fair chance of being found, helps customers to choose with confidence and gives administrators the tools to keep the content trustworthy. The core of the system is covered by 341 passing automated backend tests and 148 passing application tests.",
];
const abstract = "Local businesses depend on being found by nearby customers, and customers depend on finding businesses they can trust. The existing platforms, such as map services, social media pages and directories, rank businesses by popularity and review count, and they rely on manual or paid verification. As a result, new and small businesses remain invisible, and fake reviews, scams and spam listings are hard for customers to spot. This project targets two challenges: the unfair ranking against newly opened businesses and the lack of trust in listings and reviews. The unmet need is a discovery platform that treats new and value-driven businesses fairly and verifies and moderates content in a transparent way. Our objective is to build Khojlo, a Flutter application with a FastAPI and PostgreSQL backend, that shows new businesses first, lets customers search, filter and compare businesses, and delivers messages and notifications in real time. We also aim to verify a business automatically when it passes four checks and to send only the doubtful cases to an administrator with an audit trail. A third objective is to add an AI chatbot that answers only from stored platform data and a content-based recommender that suggests businesses from each user's interests and activity. The system was designed with object-oriented analysis and built in Agile Scrum sprints, and its logic is tested by automated backend and application tests. Khojlo gives local businesses a fair chance of being discovered and gives customers a trustworthy way to choose where to go.";
const tb = new TexBuilder({ citeKeys: CITE });
const E = (s) => tb.tex(s);
// remove guide boxes of the front matter
fm = fm.replace(/\\begin\{guide\}[\s\S]*?\\end\{guide\}\s*\n/g, "");
fm = fm.replace("Write the executive summary of your project here.", execSummary.map(E).join("\n\n"));
fm = fm.replace("Write the abstract of your project here.", E(abstract));
const abbr = [
  ["AI", "Artificial Intelligence"], ["API", "Application Programming Interface"], ["APK", "Android Package"], ["BR", "Business Rule"],
  ["DFD", "Data Flow Diagram"], ["ERD", "Entity Relationship Diagram"], ["FCM", "Firebase Cloud Messaging"], ["FR", "Functional Requirement"],
  ["FYP", "Final Year Project"], ["HTTPS", "Hypertext Transfer Protocol Secure"], ["JWT", "JSON Web Token"], ["NFR", "Non-Functional Requirement"],
  ["ORM", "Object-Relational Mapping"], ["OSM", "OpenStreetMap"], ["OTP", "One-Time Password"], ["RAG", "Retrieval-Augmented Generation"],
  ["REST", "Representational State Transfer"], ["SDD", "Software Design Description"], ["SMTP", "Simple Mail Transfer Protocol"], ["SRS", "Software Requirements Specification"],
  ["SSD", "System Sequence Diagram"], ["TLS", "Transport Layer Security"], ["UC", "Use Case"], ["UI", "User Interface"],
  ["UML", "Unified Modeling Language"], ["WSS", "WebSocket Secure"],
];
const abbrTable = "\\begin{center}\n\\begin{tabular}{|p{3cm}|p{10cm}|}\n\\hline\n" + abbr.map(([a, f]) => `\\textbf{${a}} & ${f} \\\\ \\hline`).join("\n") + "\n\\end{tabular}\n\\end{center}";
fm = fm.replace(/\\begin\{center\}\n\\begin\{tabular\}\{\|p\{3cm\}\|p\{10cm\}\|\}[\s\S]*?\\end\{center\}/, abbrTable);
fs.writeFileSync(path.join(OUT, "sections", "frontmatter.tex"), fm);

// ---------------- references.bib
fs.writeFileSync(path.join(OUT, "references.bib"), fs.readFileSync(path.join(__dirname, "references.bib"), "utf8"));

// ---------------- checks
const problems = [];
refs.forEach(r => { if (!labels.has(r) && !/^sec:/.test(r)) problems.push("undefined label " + r); });
const secLabels = new Set();
for (let i = 1; i <= 6; i++) {
  const t = fs.readFileSync(path.join(OUT, "sections", `chapter${i}.tex`), "utf8");
  for (const m of t.matchAll(/\\label\{([^}]+)\}/g)) { if (secLabels.has(m[1])) problems.push("duplicate label " + m[1]); secLabels.add(m[1]); }
  const open = (t.match(/\\begin\{(\w+\*?)\}/g) || []).length, close = (t.match(/\\end\{(\w+\*?)\}/g) || []).length;
  if (open !== close) problems.push(`chapter${i}: begin/end mismatch ${open}/${close}`);
  let depth = 0; for (const ch of t.replace(/\\[{}]/g, "")) { if (ch === "{") depth++; else if (ch === "}") depth--; if (depth < 0) { problems.push(`chapter${i}: extra }`); break; } }
  if (depth !== 0) problems.push(`chapter${i}: unbalanced braces (${depth})`);
  if (/[^\x00-\x7f]/.test(t)) problems.push(`chapter${i}: non-ASCII character`);
}
refs.forEach(r => { if (!secLabels.has(r)) problems.push("undefined label " + r); });
const bib = fs.readFileSync(path.join(OUT, "references.bib"), "utf8");
cited.forEach(n => { if (!bib.includes("{" + CITE[n] + ",")) problems.push("missing bib entry " + CITE[n]); });
console.log("figures:", figFiles.size, "labels:", secLabels.size, "cited refs:", [...cited].sort((a, b) => a - b).join(","));
console.log(problems.length ? "PROBLEMS:\n" + problems.join("\n") : "checks passed");
