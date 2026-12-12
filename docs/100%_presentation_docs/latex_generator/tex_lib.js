// TexBuilder: same API as the docx Builder (lib.js) but writes LaTeX for the COMSATS FYP template.
const fs = require("fs");
const path = require("path");
const { pngSize, DIAGRAMS } = require("../thesis/lib");

const TEXTW_CM = 15.9;      // text width of A4 with 1 inch margins
const PORTRAIT_W = 9026;    // the same width in the docx builder (dxa)

// the department template's own headings win over the titles used in the Word version
const HEAD_OVERRIDE = {
  "Current System": "Current System (if applicable to your project)",
  "Limitations and Constraints": "Limitations/Constraints",
  "Related System Analysis and Literature Review": "Related System Analysis/Literature Review",
  "Test approach and environment": "System Testing",
  "Business Rule Testing with Decision Tables": "Business Rules Testing",
};
const EQ = {
  score: "S = \\frac{m \\times C + r \\times n}{m + n}",
  prec: "\\text{Precision@}K = \\frac{|R_K \\cap L|}{K}",
  rec: "\\text{Recall@}K = \\frac{|R_K \\cap L|}{|L|}",
};
const UNI = {
  "\u2013": "--", "\u2014": "---", "\u2018": "`", "\u2019": "'", "\u201c": "``", "\u201d": "''",
  "\u2190": "$\\gets$", "\u2192": "$\\rightarrow$", "\u2264": "$\\leq$", "\u2265": "$\\geq$", "\u2212": "$-$",
  "\u2260": "$\\neq$", "\u00d7": "$\\times$", "\u2229": "$\\cap$", "\u2022": "\\textbullet{}", "\u00a0": "~",
  "\u2026": "\\ldots{}", "\u00b7": "\\textperiodcentered{}",
};

class TexBuilder {
  constructor(opts = {}) {
    this.out = [];
    this.chap = opts.chap || 0; this.sec = 0; this.sub = 0;
    this.citeOrder = []; this.citeKeys = opts.citeKeys || {};
    this.figFiles = new Set();
    this.labels = new Set(); this.refs = new Set();
    this.noSecInc = false;
  }
  emit(s) { this.out.push(s); }
  text() { return this.out.join("\n"); }

  // ---------- inline text
  escPlain(s) {
    let o = "";
    for (const ch of s) {
      if (UNI[ch]) { o += UNI[ch]; continue; }
      if (ch.charCodeAt(0) > 127) throw new Error("Unmapped character U+" + ch.charCodeAt(0).toString(16) + " near: " + s.slice(0, 60));
      switch (ch) {
        case "\\": o += "\\textbackslash{}"; break;
        case "&": o += "\\&"; break;
        case "%": o += "\\%"; break;
        case "$": o += "\\$"; break;
        case "#": o += "\\#"; break;
        case "_": o += "\\_\\allowbreak{}"; break;
        case "{": o += "\\{"; break;
        case "}": o += "\\}"; break;
        case "~": o += "\\textasciitilde{}"; break;
        case "^": o += "\\textasciicircum{}"; break;
        case '"': o += "''"; break;
        default: o += ch;
      }
    }
    // allow a line break after a slash that joins two words (paths, "and/or")
    return o.replace(/([A-Za-z])\.(?=[A-Za-z])/g, "$1.\\allowbreak{}").replace(/([A-Za-z0-9])\/(?=[A-Za-z0-9])/g, "$1/\\allowbreak{}");
  }
  // references, citations and section numbers inside a piece of text without markup
  seg(t) {
    const re = /\[\[(f|t|e|a):([\w-]+)\]\]|(?<![\[\w])\[(\d{1,2})\](?!\])|Section (\d+\.\d+(?:\.\d+)?)/g;
    let o = "", last = 0, m;
    while ((m = re.exec(t))) {
      o += this.escPlain(t.slice(last, m.index));
      if (m[1]) {
        const k = m[2];
        const mac = { f: ["figref", "fig"], t: ["tabref", "tab"], e: ["eqnref", "eq"], a: ["algoref", "alg"] }[m[1]];
        o += `\\${mac[0]}{${mac[1]}:${k}}`; this.refs.add(`${mac[1]}:${k}`);
      } else if (m[3]) {
        const n = +m[3];
        const key = this.citeKeys[n];
        if (!key) throw new Error("No BibTeX key for citation [" + n + "]");
        if (!this.citeOrder.includes(n)) this.citeOrder.push(n);
        o += `\\cite{${key}}`;
      } else {
        o += `Section~\\ref{sec:${m[4]}}`; this.refs.add(`sec:${m[4]}`);
      }
      last = m.index + m[0].length;
    }
    return o + this.escPlain(t.slice(last));
  }
  tex(text) {
    text = String(text);
    const re = /(\*\*[^*]+\*\*|\/\/[^/]+\/\/|\^\^[^^]+\^\^|__[^_]+__)/g;
    let o = "", last = 0, m;
    while ((m = re.exec(text))) {
      o += this.seg(text.slice(last, m.index));
      const tok = m[0], inner = this.seg(tok.slice(2, -2));
      if (tok.startsWith("**")) o += `\\textbf{${inner}}`;
      else if (tok.startsWith("//")) o += `\\textit{${inner}}`;
      else if (tok.startsWith("^^")) o += `\\textsuperscript{${inner}}`;
      else o += `\\textsubscript{${inner}}`;
      last = m.index + tok.length;
    }
    return o + this.seg(text.slice(last));
  }
  plainTitle(t) { return this.escPlain(t).split("\\allowbreak{}").join(""); }

  // ---------- paragraphs
  p(text, o = {}) {
    const t = this.tex(text);
    if (o.indent || o.align === "left") {
      const ind = o.indent && o.indent.left ? `\\hspace*{${(o.indent.left / 567).toFixed(2)}cm}` : "";
      this.emit(`{\\setlength{\\parskip}{1pt}\\raggedright ${ind}${t}\\par}`);
    } else this.emit(t + "\n");
  }
  ps(...texts) { texts.forEach(t => this.p(t)); }
  lead(text) { this.emit(`\\par\\noindent ${this.tex(text)}\\par\\nopagebreak`); }
  bullets(items) {
    this.emit("\\begin{itemize}");
    items.forEach(i => this.emit("  \\item " + this.tex(i)));
    this.emit("\\end{itemize}\n");
  }
  spacer(pts = 12) { this.emit(`\\vspace{${pts}pt}`); }
  pageBreak() { this.emit("\\clearpage"); }

  // ---------- headings
  chapter(title) {
    this.chap++; this.sec = 0; this.sub = 0;
    this.emit(`\\chapter{${this.plainTitle(title)}}\\label{ch:${this.chap}}\n`);
  }
  section(title) {
    // the Word version had these as extra sections; the template keeps them inside another section
    if (this.chap === 5 && title === "Evaluation Summary") { this.sub++; this.emit(`\\subsection{Evaluation Summary}\\label{sec:${this.chap}.${this.sec}.${this.sub}}\n`); return; }
    if (this.chap === 6 && title === "Limitations") { this.sub++; this.emit(`\\subsection{Limitations}\\label{sec:${this.chap}.${this.sec}.${this.sub}}\n`); return; }
    this.sec++; this.sub = 0;
    if (this.chap === 5 && title === "Automated Testing Tools") {
      this.emit(`\\section{Automated Testing}\\label{sec:${this.chap}.${this.sec}}\n`);
      this.emit("This section presents the automated testing carried out on the system.\n");
      this.sub++;
      this.emit(`\\subsection{Tools Used}\\label{sec:${this.chap}.${this.sec}.${this.sub}}\n`);
      return;
    }
    const t = HEAD_OVERRIDE[title] || title;
    this.emit(`\\section{${this.plainTitle(t)}}\\label{sec:${this.chap}.${this.sec}}\n`);
  }
  sub3(title) {
    this.sub++;
    const t = HEAD_OVERRIDE[title] || title;
    this.emit(`\\subsection{${this.plainTitle(t)}}\\label{sec:${this.chap}.${this.sec}.${this.sub}}\n`);
    this.labels.add(`sec:${this.chap}.${this.sec}.${this.sub}`);
  }

  // ---------- tables (longtable: they may break across pages, captions stay above)
  table(key, caption, widths, header, rows, o = {}) {
    const total = widths.reduce((a, b) => a + b, 0);
    const n = widths.length;
    const cm = widths.map(w => Math.max(0.9, (w / PORTRAIT_W) * TEXTW_CM - 0.5));
    const centre = (header || []).map(h => /^R\d+$/.test(h));
    const spec = "|" + cm.map((c, i) => (centre[i] ? ">{\\centering\\arraybackslash}p{" : "L{") + c.toFixed(2) + "cm}").join("|") + "|";
    const size = o.size || 21;
    const fs_ = size >= 21 ? "\\small" : size >= 19 ? "\\footnotesize" : "\\scriptsize";
    const cell = (c, i) => {
      const lines = Array.isArray(c) ? c : String(c).split("\n");
      let t = lines.filter((l, j) => !(l === "" && j > 0 && j === lines.length - 1)).map(l => this.tex(l)).join("\\newline ");
      if ((o.boldFirst && i === 0) && t) t = `\\textbf{${t}}`;
      return t;
    };
    const L = [];
    L.push("{" + fs_ + "\\renewcommand{\\arraystretch}{1.15}");
    L.push(`\\begin{longtable}{${spec}}`);
    if (caption) {
      L.push(`\\caption{${this.tex(caption)}}\\label{tab:${key}}\\\\`);
      this.labels.add(`tab:${key}`);
    }
    L.push("\\hline");
    const head = header ? header.map(h => `\\textbf{${this.tex(h)}}`).join(" & ") + " \\\\ \\hline" : "";
    if (header) {
      L.push(head); L.push("\\endfirsthead");
      L.push("\\hline"); L.push(head); L.push("\\endhead");
    }
    rows.forEach(r => L.push(r.map(cell).join(" & ") + " \\\\ \\hline"));
    L.push("\\end{longtable}}");
    L.push("\\vspace{2pt}\n");
    this.emit(L.join("\n"));
  }
  kv(key, caption, rows, w1 = 2100) {
    this.table(key, caption, [w1, PORTRAIT_W - w1], null, rows, { boldFirst: true });
  }

  // ---------- figures
  fig(key, file, caption, o = {}) {
    const cropped = path.join(path.dirname(require.resolve("../thesis/lib")), "assets", "diagrams", file);
    const fp = file.includes(":") ? file : (fs.existsSync(cropped) ? cropped : path.join(DIAGRAMS, file));
    const { w, h } = pngSize(fp);
    const landscape = o.landscape !== false && (w / h > 1.12 || o.landscape === true);
    this.figFiles.add(fp);
    const name = path.basename(fp).replace(/\.png$/i, ".jpg");
    const body = [
      "\\begin{figure}[H]", "  \\centering",
      `  \\includegraphics[width=\\textwidth,height=${landscape ? "0.84" : "0.86"}\\textheight,keepaspectratio]{${name}}`,
      `  \\caption{${this.tex(caption)}}`, `  \\label{fig:${key}}`, "\\end{figure}",
    ];
    this.labels.add(`fig:${key}`);
    this.emit(landscape ? ["\\begin{landscape}", ...body, "\\end{landscape}\n"].join("\n") : body.join("\n") + "\n");
  }
  // screenshots: items with a file are real images, the others stay placeholders (\shotframe)
  shots(items, perRow = 3) {
    const dir = path.join(path.dirname(require.resolve("../thesis/lib")), "assets", "shots");
    for (let i = 0; i < items.length; i += perRow) {
      const row = items.slice(i, i + perRow);
      const wd = (0.96 / perRow).toFixed(2);
      const h = perRow >= 4 ? "7cm" : "8cm";
      const parts = row.map(it => {
        this.labels.add(`fig:${it.key}`);
        let pic = "\\shotframe";
        if (it.file) { this.figFiles.add(path.join(dir, it.file)); pic = `\\includegraphics[width=\\linewidth,height=${h},keepaspectratio]{${it.file}}`; }
        return `  \\begin{minipage}[t]{${wd}\\textwidth}\\centering\n    ${pic}\n    \\caption{${this.tex(it.caption)}}\\label{fig:${it.key}}\n  \\end{minipage}`;
      });
      this.emit(["\\begin{figure}[H]", "  \\centering", parts.join("\\hfill\n"), "\\end{figure}\n"].join("\n"));
    }
  }

  // ---------- equations
  eq(key, text) {
    if (!EQ[key]) throw new Error("No LaTeX form for equation " + key);
    this.labels.add(`eq:${key}`);
    this.emit(`\\begin{equation}\n  ${EQ[key]}\n  \\label{eq:${key}}\n\\end{equation}\n`);
  }

  // ---------- pseudocode (algorithm + algpseudocode, as in the template)
  algo(key, title, req, ens, lines) {
    this.labels.add(`alg:${key}`);
    const L = ["\\begin{algorithm}[H]", `  \\caption{${this.tex(title)}}`, `  \\label{alg:${key}}`, "  \\begin{algorithmic}[1]",
      `    \\Require ${this.tex(req)}`, `    \\Ensure ${this.tex(ens)}`];
    lines.forEach(([lvl, t]) => L.push(`    \\State ${lvl ? `\\hspace*{${(lvl * 1.2).toFixed(1)}em}` : ""}${this.tex(t)}`));
    L.push("  \\end{algorithmic}", "\\end{algorithm}\n");
    this.emit(L.join("\n"));
  }
}
module.exports = { TexBuilder, EQ };
