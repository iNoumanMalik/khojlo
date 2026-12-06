// Helper library for building the Khojlo thesis with docx-js (COMSATS V2 template formatting rules).
const fs = require("fs");
const path = require("path");
const D = require("docx");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle,
  AlignmentType, HeadingLevel, ImageRun, Header, Footer, PageNumber, NumberFormat, SectionType,
  PageOrientation, TabStopType, LeaderType, VerticalAlign, PageBreak,
} = D;

const FONT = "Times New Roman";
const PORTRAIT_W = 9026;          // A4 with 1-inch margins
const LAND_W = 13958;
const DIAGRAMS = "D:/COMSATS/FYP/khojlo/docs/requirements/diagrams";

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

class Builder {
  constructor(registry, pages) {
    this.reg = registry || { fig: {}, tab: {}, eq: {}, alg: {} };   // key -> label number (from pass A)
    this.pages = pages || {};                                       // text key -> page number (from the PDF)
    this.newReg = { fig: {}, tab: {}, eq: {}, alg: {} };
    this.sections = [];
    this.cur = [];
    this.curProps = this.props(false);
    this.curKind = "portrait";
    this.chap = 0; this.sec = 0; this.sub = 0;
    this.n = { fig: 0, tab: 0, eq: 0, alg: 0 };
    this.toc = [];       // {level, text}
    this.figs = [];      // {label, caption}
    this.tabs = [];
    this.hdr = null; this.ftr = null;
    this.front = [];
    this.citeMap = {}; this.citeOrder = [];
  }

  // ---------- text helpers
  ref(text) {
    return text.replace(/\[\[(f|t|e|a):([\w-]+)\]\]/g, (_, k, key) => {
      const map = { f: ["fig", "Figure "], t: ["tab", "Table "], e: ["eq", "Equation "], a: ["alg", "Algorithm "] }[k];
      const num = this.reg[map[0]][key];
      if (!num) return map[1] + "?";
      return k === "e" ? `Equation (${num})` : map[1] + num;
    });
  }
  cite(text) {   // renumber [n] citations by order of first appearance (IEEE)
    return text.replace(/(?<![\[\w])\[(\d{1,2})\](?!\])/g, (_, n) => {
      n = +n;
      if (!this.citeMap[n]) { this.citeOrder.push(n); this.citeMap[n] = this.citeOrder.length; }
      return `[${this.citeMap[n]}]`;
    });
  }
  runs(text, base = {}) {
    text = this.cite(this.ref(String(text)));
    const out = [];
    const re = /(\*\*[^*]+\*\*|\/\/[^/]+\/\/|\^\^[^^]+\^\^|__[^_]+__)/g;
    let last = 0, m;
    while ((m = re.exec(text))) {
      if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), font: FONT, ...base }));
      const tok = m[0];
      if (tok.startsWith("**")) out.push(new TextRun({ text: tok.slice(2, -2), bold: true, font: FONT, ...base }));
      else if (tok.startsWith("//")) out.push(new TextRun({ text: tok.slice(2, -2), italics: true, font: FONT, ...base }));
      else if (tok.startsWith("^^")) out.push(new TextRun({ text: tok.slice(2, -2), superScript: true, font: FONT, ...base }));
      else out.push(new TextRun({ text: tok.slice(2, -2), subScript: true, font: FONT, ...base }));
      last = m.index + tok.length;
    }
    if (last < text.length) out.push(new TextRun({ text: text.slice(last), font: FONT, ...base }));
    return out;
  }

  // ---------- section handling
  props(landscape) {
    return {
      page: {
        size: { width: 11906, height: 16838, orientation: landscape ? PageOrientation.LANDSCAPE : PageOrientation.PORTRAIT },
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440, header: 708, footer: 708 },
      },
    };
  }
  flush(extra = {}) {
    if (this.cur.length) {
      this.sections.push({ properties: { ...this.curProps, ...extra.props }, headers: extra.headers || this.curHeaders, footers: extra.footers || this.curFooters, children: this.cur });
    }
    this.cur = [];
  }
  startSection(kind, props = {}) {
    this.flush();
    this.curKind = kind;
    this.curProps = { ...this.props(kind === "landscape"), ...props };
  }
  add(...els) { this.cur.push(...els); }

  // ---------- paragraphs
  p(text, o = {}) {
    this.add(new Paragraph({
      children: this.runs(text, o.run || {}),
      alignment: o.align || AlignmentType.JUSTIFIED,
      spacing: { line: 276, before: o.before || 0, after: o.after === undefined ? 140 : o.after },
      indent: o.indent, keepNext: o.keepNext, keepLines: o.keepLines,
    }));
  }
  ps(...texts) { texts.forEach(t => this.p(t)); }
  // a short lead-in line inside a section, e.g. "Unit Testing 1: ..."
  lead(text) { this.p(text, { keepNext: true, before: 60 }); }
  bullets(items) {
    items.forEach(t => this.add(new Paragraph({
      children: this.runs(t), numbering: { reference: "bul", level: 0 },
      alignment: AlignmentType.JUSTIFIED, spacing: { line: 276, after: 80 },
    })));
  }
  center(text, size = 12, o = {}) {
    this.add(new Paragraph({ children: this.runs(text, { size: size * 2, bold: o.bold, italics: o.italics }), alignment: AlignmentType.CENTER, spacing: { line: 276, after: o.after === undefined ? 120 : o.after, before: o.before || 0 } }));
  }
  spacer(pts = 12) { this.add(new Paragraph({ children: [], spacing: { after: pts * 20 } })); }
  pageBreak() { this.add(new Paragraph({ children: [new PageBreak()] })); }

  // ---------- headings (numbered here, recorded for the static TOC)
  chapter(title) {
    this.chap++; this.sec = 0; this.sub = 0;
    this.n.fig = 0; this.n.tab = 0; this.n.eq = 0; this.n.alg = 0;
    const text = `Chapter ${this.chap}: ${title}`;
    this.toc.push({ level: 0, text });
    this.add(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun({ text, font: FONT, bold: true, size: 36 })], spacing: { before: 0, after: 240 }, keepNext: true }));
  }
  section(title) {
    this.sec++; this.sub = 0;
    const text = `${this.chap}.${this.sec} ${title}`;
    this.toc.push({ level: 1, text });
    this.add(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text, font: FONT, bold: true, size: 28 })], spacing: { before: 280, after: 120 }, keepNext: true }));
  }
  sub3(title) {
    this.sub++;
    const text = `${this.chap}.${this.sec}.${this.sub} ${title}`;
    this.toc.push({ level: 2, text });
    this.add(new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text, font: FONT, bold: true, size: 26 })], spacing: { before: 200, after: 100 }, keepNext: true }));
  }
  frontTitle(text) {   // size 14, bold, underlined, caps, centred (checklist item 27)
    this.add(new Paragraph({ heading: HeadingLevel.HEADING_1, alignment: AlignmentType.CENTER, children: [new TextRun({ text: text.toUpperCase(), font: FONT, bold: true, underline: {}, size: 28 })], spacing: { before: 0, after: 280 }, keepNext: true }));
  }

  // ---------- captions
  caption(text, align = AlignmentType.CENTER, keepNext = false) {
    this.add(new Paragraph({ children: this.runs(text, { italics: true, size: 22 }), alignment: align, spacing: { line: 276, before: 80, after: 160 }, keepNext }));
  }
  tableCaption(key, text) {
    const num = `${this.chap}.${++this.n.tab}`;
    this.newReg.tab[key] = num;
    this.tabs.push({ label: `Table ${num}`, caption: text });
    this.add(new Paragraph({ children: this.runs(`Table ${num}: ${text}`, { italics: true, size: 22 }), alignment: AlignmentType.CENTER, spacing: { line: 276, before: 160, after: 80 }, keepNext: true }));
  }

  // ---------- tables
  cell(text, w, o = {}) {
    const lines = Array.isArray(text) ? text : String(text).split("\n");
    return new TableCell({
      width: { size: w, type: WidthType.DXA },
      shading: o.fill ? { type: ShadingType.CLEAR, fill: o.fill, color: "auto" } : undefined,
      verticalAlign: o.valign || VerticalAlign.TOP,
      columnSpan: o.span,
      margins: { top: o.pad === undefined ? 50 : o.pad, bottom: o.pad === undefined ? 50 : o.pad, left: 90, right: 90 },
      children: lines.map(l => new Paragraph({
        children: this.runs(l, { size: (o.size || 21), bold: o.bold }),
        alignment: o.align || AlignmentType.LEFT, spacing: { line: 252, after: 20 }, keepNext: !!o.keep,
      })),
    });
  }
  table(key, caption, widths, header, rows, o = {}) {
    if (caption) this.tableCaption(key, caption);
    const total = widths.reduce((a, b) => a + b, 0);
    const trs = [];
    if (header) trs.push(new TableRow({ tableHeader: true, cantSplit: true, children: header.map((h, i) => this.cell(h, widths[i], { bold: true, fill: "D9D9D9", size: o.size, keep: o.keep })) }));
    rows.forEach(r => trs.push(new TableRow({ cantSplit: o.split ? false : true, children: r.map((c, i) => this.cell(c, widths[i], { size: o.size, pad: o.pad, keep: o.keep, bold: o.boldFirst && i === 0, fill: o.fillFirst && i === 0 ? "F2F2F2" : undefined })) })));
    this.add(new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths, rows: trs }));
    this.add(new Paragraph({ children: [], spacing: { after: 120 } }));
  }
  // two-column "label | value" table (use-case descriptions)
  kv(key, caption, rows, w1 = 2100) {
    this.table(key, caption, [w1, PORTRAIT_W - w1], null, rows, { boldFirst: true, fillFirst: true, split: true });
  }

  // ---------- figures
  fig(key, file, caption, o = {}) {
    const cropped = path.join(__dirname, "assets", "diagrams", file);
    const fp = file.includes(":") ? file : (fs.existsSync(cropped) ? cropped : path.join(DIAGRAMS, file));
    const { w, h } = pngSize(fp);
    const landscape = o.landscape !== false && (w / h > 1.12 || o.landscape === true);
    const maxW = landscape ? 925 : 590, maxH = landscape ? 555 : (o.maxH || 850);
    const s = Math.min(maxW / w, maxH / h);
    const num = `${this.chap}.${++this.n.fig}`;
    this.newReg.fig[key] = num;
    this.figs.push({ label: `Figure ${num}`, caption });
    const prev = this.curKind;
    if (landscape && prev !== "landscape") this.startSection("landscape");
    else if (!landscape && prev === "landscape") this.startSection("portrait");
    this.add(new Paragraph({ children: [new ImageRun({ type: "png", data: fs.readFileSync(fp), transformation: { width: Math.round(w * s), height: Math.round(h * s) }, altText: { title: caption, description: caption, name: key } })], alignment: AlignmentType.CENTER, spacing: { before: 60, after: 60 }, keepNext: true }));
    this.add(new Paragraph({ children: this.runs(`Figure ${num}: ${caption}`, { italics: true, size: 22 }), alignment: AlignmentType.CENTER, spacing: { line: 276, before: 80, after: 160 } }));
    if (landscape) this.startSection("portrait");
  }
  // placeholder frames for screenshots the team will insert (caption below each frame)
  shots(items, perRow = 3) {
    const colW = Math.floor(PORTRAIT_W / perRow);
    for (let i = 0; i < items.length; i += perRow) {
      const row = items.slice(i, i + perRow);
      const frames = [], caps = [];
      row.forEach(it => {
        const num = `${this.chap}.${++this.n.fig}`;
        this.newReg.fig[it.key] = num;
        this.figs.push({ label: `Figure ${num}`, caption: it.caption });
        const b = { style: BorderStyle.DASHED, size: 6, color: "7F7F7F" };
        const none0 = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
        if (it.file) {
          const fp = path.join(__dirname, "assets", "shots", it.file);
          const dim = (() => { const d = fs.readFileSync(fp); let i = 2; while (i < d.length) { if (d[i] !== 0xFF) { i++; continue; } const m = d[i + 1]; if (m >= 0xC0 && m <= 0xC3) return { h: d.readUInt16BE(i + 5), w: d.readUInt16BE(i + 7) }; i += 2 + d.readUInt16BE(i + 2); } return { w: 540, h: 1200 }; })();
          const pw = Math.floor((colW / 15) * 0.9), ph = Math.round(pw * dim.h / dim.w);   // dxa -> px (96 dpi)
          frames.push(new TableCell({ width: { size: colW, type: WidthType.DXA }, borders: { top: none0, bottom: none0, left: none0, right: none0 }, verticalAlign: VerticalAlign.TOP, margins: { top: 40, bottom: 20, left: 40, right: 40 },
            children: [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, children: [new ImageRun({ type: "jpg", data: fs.readFileSync(fp), transformation: { width: pw, height: ph }, altText: { title: it.caption, description: it.caption, name: it.key } })] })] }));
        } else {
        frames.push(new TableCell({ width: { size: colW, type: WidthType.DXA }, borders: { top: b, bottom: b, left: b, right: b }, verticalAlign: VerticalAlign.CENTER, margins: { top: 1100, bottom: 1100, left: 120, right: 120 },
          children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "[Insert screenshot]", font: FONT, size: 22, color: "595959" })] }), new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: it.caption, font: FONT, size: 20, color: "595959" })] })] }));
        }
        caps.push(new TableCell({ width: { size: colW, type: WidthType.DXA }, borders: { top: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, bottom: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, left: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, right: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" } },
          children: [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 160 }, children: this.runs(`Figure ${num}: ${it.caption}`, { italics: true, size: 22 }) })] }));
      });
      const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
      while (frames.length < perRow) { frames.push(new TableCell({ width: { size: colW, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none }, children: [new Paragraph("")] })); caps.push(new TableCell({ width: { size: colW, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none }, children: [new Paragraph("")] })); }
      this.add(new Table({ width: { size: colW * perRow, type: WidthType.DXA }, columnWidths: Array(perRow).fill(colW), rows: [new TableRow({ cantSplit: true, children: frames }), new TableRow({ cantSplit: true, children: caps })] }));
    }
  }

  // ---------- equations: centred text, number at the right margin
  eq(key, text) {
    const num = `${this.chap}.${++this.n.eq}`;
    this.newReg.eq[key] = num;
    this.add(new Paragraph({
      tabStops: [{ type: TabStopType.CENTER, position: PORTRAIT_W / 2 }, { type: TabStopType.RIGHT, position: PORTRAIT_W }],
      spacing: { line: 276, before: 160, after: 200 },
      children: [new TextRun({ text: "\t", font: FONT }), ...this.runs(text, { italics: true }), new TextRun({ text: `\t(${num})`, font: FONT })],
    }));
  }

  // ---------- pseudocode: caption on top, numbered lines in a box
  algo(key, title, req, ens, lines) {
    const num = `${this.chap}.${++this.n.alg}`;
    this.newReg.alg[key] = num;
    this.add(new Paragraph({ children: this.runs(`Algorithm ${num}: ${title}`, { italics: true, size: 22 }), alignment: AlignmentType.CENTER, spacing: { before: 160, after: 80 }, keepNext: true }));
    const b = { style: BorderStyle.SINGLE, size: 6, color: "595959" };
    const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
    const rows = [];
    const mk = (label, text, bold) => new TableRow({ cantSplit: true, children: [
      new TableCell({ width: { size: 700, type: WidthType.DXA }, borders: { top: none, bottom: none, left: b, right: none }, margins: { top: 20, bottom: 20, left: 90, right: 60 }, children: [new Paragraph({ spacing: { line: 252 }, children: this.runs(label, { size: 21, bold: true }) })] }),
      new TableCell({ width: { size: PORTRAIT_W - 700, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: b }, margins: { top: 20, bottom: 20, left: 60, right: 90 }, children: [new Paragraph({ spacing: { line: 252 }, children: this.runs(text, { size: 21 }) })] }),
    ] });
    rows.push(new TableRow({ cantSplit: true, children: [
      new TableCell({ width: { size: 700, type: WidthType.DXA }, borders: { top: b, bottom: none, left: b, right: none }, margins: { top: 40, bottom: 20, left: 90, right: 60 }, children: [new Paragraph({ children: this.runs("**Input:**", { size: 21 }) })] }),
      new TableCell({ width: { size: PORTRAIT_W - 700, type: WidthType.DXA }, borders: { top: b, bottom: none, left: none, right: b }, margins: { top: 40, bottom: 20, left: 60, right: 90 }, children: [new Paragraph({ children: this.runs(req, { size: 21 }) })] }),
    ] }));
    rows.push(mk("**Output:**", ens));
    lines.forEach(([lvl, t], i) => {
      const indent = "\u00A0\u00A0\u00A0\u00A0".repeat(lvl);
      rows.push(new TableRow({ cantSplit: true, children: [
        new TableCell({ width: { size: 700, type: WidthType.DXA }, borders: { top: none, bottom: i === lines.length - 1 ? b : none, left: b, right: none }, margins: { top: 10, bottom: 10, left: 90, right: 60 }, children: [new Paragraph({ spacing: { line: 252 }, children: [new TextRun({ text: `${i + 1}:`, font: FONT, size: 21 })] })] }),
        new TableCell({ width: { size: PORTRAIT_W - 700, type: WidthType.DXA }, borders: { top: none, bottom: i === lines.length - 1 ? b : none, left: none, right: b }, margins: { top: 10, bottom: 10, left: 60, right: 90 }, children: [new Paragraph({ spacing: { line: 252 }, children: this.runs(indent + t, { size: 21 }) })] }),
      ] }));
    });
    this.add(new Table({ width: { size: PORTRAIT_W, type: WidthType.DXA }, columnWidths: [700, PORTRAIT_W - 700], rows }));
    this.add(new Paragraph({ children: [], spacing: { after: 120 } }));
  }

  // ---------- static lists with page numbers (dot leaders)
  leaderLine(text, page, indent = 0, o = {}) {
    this.add(new Paragraph({
      tabStops: [{ type: TabStopType.RIGHT, position: PORTRAIT_W, leader: LeaderType.DOT }],
      indent: { left: indent, hanging: o.hanging || 0, right: o.right || 0 },
      spacing: { line: 276, after: o.after === undefined ? 60 : o.after, before: o.before || 0 },
      children: [new TextRun({ text, font: FONT, bold: o.bold, size: 24 }), new TextRun({ text: "\t" + (page === undefined ? "" : page), font: FONT, size: 24 })],
    }));
  }
}

module.exports = { Builder, D, FONT, PORTRAIT_W, LAND_W, DIAGRAMS, pngSize };
