// Builds the Architecture Document in the Virtusa template layout (TMP-AD-AD-5-002) from ARCHITECTURE.md.
// The Markdown file is the source of truth; this export is regenerated, never edited by hand.
//
//   cd docs/architecture/export && npm install && npm run export
//   (Windows + Word, optional) powershell -File finalize_with_word.ps1   # fills in the TOC, writes the PDF
//
// Layout follows the template page by page:
//   cover (logo bar, address block, "Architecture Document for <Project>", dot rule, <Project>-<Component>-AD-<Version>)
//   → TABLE OF CONTENTS → Document Revisions + Note → Document Approval   (header/footer, no page numbers)
//   → sections 1–7 and Appendix, each section on a new page              (page numbers start at 1)
// Header: Virtusa logo + ruled line + <Company Name>.  Footer: copyright / template ID, document name /
// page / date, CLIENT CONFIDENTIAL.  US Letter, Calibri body, Arial header/footer.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  AlignmentType, BorderStyle, Document, ExternalHyperlink, Footer, Header, HeadingLevel, ImageRun, LeaderType,
  LevelFormat, Packer, PageBreak, PageNumber, Paragraph, ShadingType, Table, TableCell, TableLayoutType,
  TableOfContents, TableRow, TabStopType, TextRun, VerticalAlign, WidthType,
} from "docx";

const HERE = path.dirname(fileURLToPath(import.meta.url));
// ARCH_DOC_DIR lets the exporter run from another folder (e.g. when node_modules lives elsewhere).
const DOC_DIR = process.env.ARCH_DOC_DIR ? path.resolve(process.env.ARCH_DOC_DIR) : path.resolve(HERE, "..");
const SOURCE = path.join(DOC_DIR, "ARCHITECTURE.md");
const OUTPUT = path.join(DOC_DIR, "TalentPath_Architecture_Document.docx");
const LOGO = fs.readFileSync(path.join(DOC_DIR, "export", "assets", "virtusa_logo.png"));

// ------------------------------------------------------------------ page geometry (template: US Letter)
const PAGE = { width: 12240, height: 15840 };
const MARGIN = { top: 1800, bottom: 1600, left: 1800, right: 1760, header: 460, footer: 700 };
const CONTENT_W = PAGE.width - MARGIN.left - MARGIN.right; // 8680
const COVER_MARGIN = { top: 500, bottom: 720, left: 540, right: 520, header: 300, footer: 300 };
const COVER_W = PAGE.width - COVER_MARGIN.left - COVER_MARGIN.right;

const BODY_FONT = "Calibri";
const HF_FONT = "Arial";
const MACRO_BLUE = "0000FF"; // template's filled-in macro fields (<Project Name>, <Date>, …)
const LINK_BLUE = "0563C1";
const NONE = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const NO_BORDERS = { top: NONE, bottom: NONE, left: NONE, right: NONE, insideHorizontal: NONE, insideVertical: NONE };
const LINE = { style: BorderStyle.SINGLE, size: 6, color: "000000" };
const CELL_LINE = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const CELL_BORDERS = { top: CELL_LINE, bottom: CELL_LINE, left: CELL_LINE, right: CELL_LINE };

// ------------------------------------------------------------------ front matter
const raw = fs.readFileSync(SOURCE, "utf8").replace(/\r\n/g, "\n");
const fm = raw.match(/^---\n([\s\S]*?)\n---\n/);
if (!fm) throw new Error("ARCHITECTURE.md must start with YAML front matter");
const meta = { authors: [] };
let inAuthors = false;
for (const line of fm[1].split("\n")) {
  const item = line.match(/^\s+-\s+(.*)$/);
  if (inAuthors && item) { meta.authors.push(item[1].trim()); continue; }
  const kv = line.match(/^(\w+):\s*(.*)$/);
  if (kv) { inAuthors = kv[1] === "authors"; if (!inAuthors) meta[kv[1]] = kv[2].replace(/^"|"$/g, ""); }
}
meta.header_company ||= `Team ${meta.team}`;
const body = raw.slice(fm[0].length).replace(/<!--[\s\S]*?-->/g, "");

// ------------------------------------------------------------------ inline markdown → runs
function runs(text, base = {}) {
  const out = [];
  // Italic needs a non-word character before the opening * so names like O*NET stay literal.
  const re = /(\*\*([^*]+)\*\*|`([^`]+)`|(?<![\w*])\*(?!\s)([^*]+?)(?<!\s)\*(?![\w*])|\[([^\]]+)\]\(([^)]+)\))/g;
  let last = 0;
  let m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    if (m[2] !== undefined) {
      // Template style: the "Note:" label is bold and underlined.
      out.push(...runs(m[2], { ...base, bold: true, ...(m[2] === "Note:" ? { underline: {} } : {}) }));
    } else if (m[3] !== undefined) {
      out.push(new TextRun({ text: m[3], ...base, font: "Consolas", size: Math.max(16, (base.size || 24) - 4) }));
    } else if (m[4] !== undefined) out.push(...runs(m[4], { ...base, italics: true }));
    else if (m[5] !== undefined) out.push(new TextRun({ text: m[5], ...base, color: LINK_BLUE, underline: {} }));
    last = re.lastIndex;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}
const plain = (s) => s.replace(/\*\*|`/g, "").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");

// ------------------------------------------------------------------ figures
function figure(alt, rel) {
  const file = path.join(DOC_DIR, rel);
  if (!fs.existsSync(file)) throw new Error(`missing figure ${rel} — run diagrams/build_diagrams.py`);
  const data = fs.readFileSync(file);
  const w = data.readUInt32BE(16);
  const h = data.readUInt32BE(20);
  const maxW = CONTENT_W / 1440 * 96;
  const maxH = 8.2 * 96; // keep tall figures on one page
  const scale = Math.min(maxW / w, maxH / h, 1);
  // Template caption style: "FIGURE 1: Title", bold, under the figure.
  const caption = alt.replace(/^Figure\s+(\d+)\s*[:—-]\s*/i, "FIGURE $1: ");
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 120 }, keepNext: true,
      children: [new ImageRun({ type: "png", data, transformation: { width: Math.round(w * scale), height: Math.round(h * scale) },
        altText: { title: caption, description: caption, name: path.basename(rel) } })] }),
    new Paragraph({ spacing: { before: 60, after: 280 }, children: [new TextRun({ text: caption, bold: true, size: 22 })] }),
  ];
}

// ------------------------------------------------------------------ tables
function splitRow(line) {
  return line.trim().replace(/^\|/, "").replace(/\|$/, "").split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
}

function table(lines) {
  const rows = lines.filter((l, i) => !(i === 1 && /^\|?\s*:?-{2,}/.test(l.trim()))).map(splitRow);
  const cols = Math.max(...rows.map((r) => r.length));
  const first = plain(rows[0][0] || "");
  // Template-specific tables keep the template's look.
  const kind = first === "Date" && cols === 4 ? "revisions"
    : first === "Signature" ? "approval"
      : first === "Models" ? "models" : "generic";
  const weight = Array.from({ length: cols }, (_, c) =>
    Math.max(13, Math.min(60, Math.max(...rows.map((r) => plain(r[c] || "").length)))));
  if (kind === "approval") weight.fill(1);
  if (kind === "revisions") weight.splice(0, 4, 22, 14, 38, 26); // template column proportions
  if (kind === "models") { weight[0] = 30; weight[1] = 70; }
  // Every column is at least as wide as its longest word (≈105 twips per 10 pt character + cell padding),
  // so words are never broken mid-word; the remaining width is shared by content weight.
  const minW = Array.from({ length: cols }, (_, c) => 260 + 105 * Math.max(...rows.map((r) =>
    Math.max(0, ...plain(r[c] || "").split(/[\s/]+/).filter((w) => !w.startsWith("`")).map((w) => w.length)))));
  const total = weight.reduce((a, b) => a + b, 0);
  let widths = weight.map((w) => CONTENT_W * w / total);
  for (let pass = 0; pass < 3; pass++) {
    const short = widths.map((w, c) => w < minW[c]);
    if (!short.some(Boolean)) break;
    const fixed = widths.reduce((s, w, c) => s + (short[c] ? minW[c] : 0), 0);
    const flexWeight = weight.reduce((s, w, c) => s + (short[c] ? 0 : w), 0);
    widths = widths.map((w, c) => short[c] ? minW[c] : (CONTENT_W - fixed) * weight[c] / flexWeight);
  }
  widths = widths.map(Math.floor);
  widths[cols - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);

  const cell = (text, ri, ci, w) => {
    const header = ri === 0;
    let fill;
    let style = { size: 20 };
    let align = AlignmentType.LEFT;
    if (kind === "revisions") {
      if (header) { fill = "C0C0C0"; style = { size: 20, bold: true }; align = AlignmentType.CENTER; }
      else if (ci === 0) fill = "DDDDDD";
    } else if (kind === "approval") {
      style = { size: 22, bold: true };
    } else if (kind === "models") {
      style = { size: 20, bold: true, italics: true };
    } else if (header) {
      fill = "D9D9D9"; style = { size: 20, bold: true };
    }
    return new TableCell({
      width: { size: w, type: WidthType.DXA },
      borders: CELL_BORDERS,
      margins: { top: 50, bottom: 50, left: 100, right: 100 },
      shading: fill ? { type: ShadingType.CLEAR, color: "auto", fill } : undefined,
      children: [new Paragraph({ alignment: align, spacing: { before: 0, after: 0, line: 240 }, children: runs(text || "", style) })],
    });
  };
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA },
    columnWidths: widths,
    layout: TableLayoutType.FIXED,
    rows: rows.map((r, ri) => new TableRow({
      tableHeader: ri === 0 && kind === "generic",
      cantSplit: true,
      children: widths.map((w, ci) => cell(r[ci], ri, ci, w)),
    })),
  });
}

// ------------------------------------------------------------------ headings
// "1 Introduction" → "1<tab>Introduction", as in the template (number, then the title at a tab stop).
function numbered(text, tabPos) {
  const m = plain(text).match(/^(\d+(?:\.\d+)*\.?)\s+(.*)$/);
  return m ? [new TextRun(m[1]), new TextRun(`\t${m[2]}`)] : [new TextRun(plain(text))];
}
const frontHeading = (text) => new Paragraph({
  spacing: { before: 0, after: 320 }, keepNext: true, border: { bottom: LINE },
  children: [new TextRun({ text, bold: true, size: 24 })],
});

// ------------------------------------------------------------------ block parser
let listInstance = 0;
function blocks(md, { front = false } = {}) {
  const out = [];
  const lines = md.split("\n");
  let i = 0;
  let inAppendix = false;
  let firstFront = true;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    let m;
    if ((m = line.match(/^(#{1,3})\s+(.*)$/))) {
      const level = m[1].length;
      if (front) {
        // Revisions/Approval are not numbered sections and stay out of the table of contents.
        if (level === 1 && !firstFront) out.push(new Paragraph({ spacing: { before: 240, after: 0 }, children: [] }));
        firstFront = false;
        out.push(frontHeading(plain(m[2])));
      } else if (level === 1) {
        inAppendix = /^appendix/i.test(plain(m[2]));
        out.push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: numbered(m[2]) }));
      } else if (level === 2) {
        out.push(new Paragraph({ heading: HeadingLevel.HEADING_2,
          tabStops: [{ type: TabStopType.LEFT, position: inAppendix ? 840 : 580 }], children: numbered(m[2]) }));
      } else {
        out.push(new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(plain(m[2]))] }));
      }
      i++; continue;
    }
    if ((m = line.match(/^!\[([^\]]*)\]\(([^)]+)\)\s*$/))) { out.push(...figure(m[1], m[2])); i++; continue; }
    if (line.trim().startsWith("|")) {
      const tl = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) tl.push(lines[i++]);
      out.push(table(tl));
      out.push(new Paragraph({ spacing: { before: 0, after: 120 }, children: [] }));
      continue;
    }
    if (/^\s*[-*]\s+/.test(line)) {
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
        const depth = Math.min(1, Math.floor(lines[i].match(/^\s*/)[0].length / 2));
        out.push(new Paragraph({ numbering: { reference: "bullets", level: depth }, spacing: { after: 60 },
          children: runs(lines[i].replace(/^\s*[-*]\s+/, "")) }));
        i++;
      }
      out.push(new Paragraph({ spacing: { before: 0, after: 60 }, children: [] }));
      continue;
    }
    if (/^\s*\d+\.\s+/.test(line)) {
      const instance = ++listInstance;
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        out.push(new Paragraph({ numbering: { reference: "numbers", level: 0, instance }, spacing: { after: 60 },
          children: runs(lines[i].replace(/^\s*\d+\.\s+/, "")) }));
        i++;
      }
      out.push(new Paragraph({ spacing: { before: 0, after: 60 }, children: [] }));
      continue;
    }
    if (line.startsWith(">")) {
      const q = [];
      while (i < lines.length && lines[i].startsWith(">")) q.push(lines[i++].replace(/^>\s?/, ""));
      out.push(new Paragraph({ indent: { left: 360 }, children: runs(q.join(" "), { italics: true }) }));
      continue;
    }
    const p = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,3}\s|!\[|\||\s*[-*]\s|\s*\d+\.\s|>)/.test(lines[i])) p.push(lines[i++].trim());
    out.push(new Paragraph({ children: runs(p.join(" ")) }));
  }
  return out;
}

// ------------------------------------------------------------------ cover page
const logoRun = (w, h) => new ImageRun({ type: "png", data: LOGO, transformation: { width: w, height: h },
  altText: { title: "Virtusa", description: "Virtusa logo", name: "virtusa_logo" } });
const addr = (children) => new Paragraph({ indent: { left: 8560 }, spacing: { before: 0, after: 0, line: 240 }, children });
const a = (text, extra = {}) => new TextRun({ text, font: HF_FONT, size: 18, ...extra });
const link = (text, url) => new ExternalHyperlink({ link: url, children: [new TextRun({ text, font: HF_FONT, size: 18, color: LINK_BLUE, underline: {} })] });
const [idProject, idComponent] = [meta.project, meta.component];

const cover = [
  addr([a("Virtusa Corp.", { bold: true })]),
  addr([a("2000 West Park Drive")]),
  addr([a("Westboro, MA 01581")]),
  addr([a("Phone : (508) 389-7300")]),
  addr([a("Fax     : (508) 366 9901")]),
  addr([a("E-mail : "), link("info@virtusa.com", "mailto:info@virtusa.com")]),
  addr([a("URL  : "), link("www.virtusa.com", "https://www.virtusa.com")]),
  new Paragraph({ spacing: { before: 0, after: 0 }, children: [] }),
  new Table({
    width: { size: COVER_W, type: WidthType.DXA }, columnWidths: [1960, COVER_W - 1960], layout: TableLayoutType.FIXED,
    borders: NO_BORDERS,
    rows: [new TableRow({ children: [
      new TableCell({ width: { size: 1960, type: WidthType.DXA }, borders: NO_BORDERS, margins: { left: 0, right: 0, top: 0, bottom: 0 },
        children: [new Paragraph({ spacing: { before: 0, after: 0 }, children: [logoRun(115, 43)] })] }),
      new TableCell({ width: { size: COVER_W - 1960, type: WidthType.DXA }, borders: NO_BORDERS, verticalAlign: VerticalAlign.CENTER,
        shading: { type: ShadingType.CLEAR, color: "auto", fill: "E6E6E6" },
        children: [new Paragraph({ spacing: { before: 120, after: 120 }, children: [] })] }),
    ] })],
  }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 3300, after: 0 },
    children: [new TextRun({ text: "Architecture Document for", font: BODY_FONT, bold: true, size: 72 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 0, after: 0 },
    children: [new TextRun({ text: meta.project, font: BODY_FONT, bold: true, italics: true, size: 72, color: MACRO_BLUE })] }),
  new Paragraph({ alignment: AlignmentType.DISTRIBUTE, spacing: { before: 1100, after: 0 },
    children: [new TextRun({ text: ".........", font: BODY_FONT, bold: true, size: 40 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 4300, after: 0 }, children: [
    new TextRun({ text: `${idProject}-${idComponent}`, font: BODY_FONT, bold: true, italics: true, size: 30, color: MACRO_BLUE }),
    new TextRun({ text: "-AD-", font: BODY_FONT, size: 30 }),
    new TextRun({ text: meta.version, font: BODY_FONT, bold: true, italics: true, size: 30, color: MACRO_BLUE }),
  ] }),
];

// ------------------------------------------------------------------ header / footer
const header = () => new Header({ children: [new Table({
  width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [1820, CONTENT_W - 1820], layout: TableLayoutType.FIXED,
  borders: NO_BORDERS,
  rows: [new TableRow({ children: [
    new TableCell({ width: { size: 1820, type: WidthType.DXA }, borders: NO_BORDERS, margins: { left: 0, right: 0, top: 0, bottom: 0 },
      children: [new Paragraph({ spacing: { before: 0, after: 0 }, children: [logoRun(115, 43)] })] }),
    new TableCell({ width: { size: CONTENT_W - 1820, type: WidthType.DXA }, verticalAlign: VerticalAlign.BOTTOM,
      borders: { top: NONE, left: NONE, right: NONE, bottom: LINE }, margins: { left: 0, right: 0, top: 0, bottom: 20 },
      children: [new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { before: 0, after: 0 },
        children: [new TextRun({ text: meta.header_company, font: HF_FONT, size: 20, bold: true, italics: true, color: MACRO_BLUE })] })] }),
  ] })],
}), new Paragraph({ spacing: { before: 0, after: 0 }, children: [] })] });

const f = (text, extra = {}) => new TextRun({ text, font: HF_FONT, size: 20, ...extra });
const footer = (withPageNumber) => new Footer({ children: [
  new Paragraph({ border: { top: LINE }, spacing: { before: 0, after: 0 }, tabStops: [{ type: TabStopType.LEFT, position: 5460 }],
    children: [f("Copyright © Virtusa Corporation"), f("\tTemplate ID: TMP-AD-AD-5-002")] }),
  new Paragraph({ spacing: { before: 0, after: 0 },
    tabStops: [{ type: TabStopType.CENTER, position: 4700 }, { type: TabStopType.RIGHT, position: CONTENT_W }],
    children: [
      f("Architecture Document for "), f(meta.project, { italics: true, color: MACRO_BLUE }),
      f("\t"), ...(withPageNumber ? [new TextRun({ children: [PageNumber.CURRENT], font: HF_FONT, size: 20 })] : []),
      f("\t"), f(meta.date, { bold: true, italics: true, color: MACRO_BLUE }),
    ] }),
  new Paragraph({ spacing: { before: 0, after: 0 }, children: [f("CLIENT CONFIDENTIAL")] }),
] });

// ------------------------------------------------------------------ document parts
const split = body.indexOf("\n# 1 ");
if (split < 0) throw new Error("ARCHITECTURE.md must contain '# 1 Introduction'");
const toc = [
  new Paragraph({ spacing: { before: 400, after: 240 }, border: { bottom: LINE },
    children: [new TextRun({ text: "TABLE OF CONTENTS", bold: true, size: 24 })] }),
  new TableOfContents("Table of Contents", { hyperlink: true, headingStyleRange: "1-2" }),
  new Paragraph({ children: [new PageBreak()] }),
];
const frontBlocks = blocks(body.slice(0, split), { front: true });
const mainBlocks = blocks(body.slice(split));

const heading = (size, extra = {}) => ({ run: { font: BODY_FONT, size, bold: true, color: "000000", ...extra } });
const doc = new Document({
  creator: `Team ${meta.team}`,
  title: meta.title,
  description: `${meta.document_id} — generated from docs/architecture/ARCHITECTURE.md`,
  features: { updateFields: true },
  styles: {
    default: { document: { run: { font: BODY_FONT, size: 24 },
      paragraph: { spacing: { after: 160, line: 252 }, alignment: AlignmentType.JUSTIFIED } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(28),
        paragraph: { spacing: { before: 0, after: 280 }, keepNext: true, keepLines: true, outlineLevel: 0,
          alignment: AlignmentType.LEFT, tabStops: [{ type: TabStopType.LEFT, position: 440 }] } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(24, { italics: true }),
        paragraph: { spacing: { before: 320, after: 200 }, keepNext: true, keepLines: true, outlineLevel: 1,
          alignment: AlignmentType.LEFT } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(22),
        paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, keepLines: true, outlineLevel: 2,
          alignment: AlignmentType.LEFT } },
      // Table of contents entries, as in the template: level 1 bold capitals, level 2 small capitals, dot leaders.
      { id: "TOC1", name: "toc 1", basedOn: "Normal", next: "Normal", run: { font: BODY_FONT, size: 22, bold: true, allCaps: true },
        paragraph: { spacing: { before: 200, after: 60 }, alignment: AlignmentType.LEFT,
          tabStops: [{ type: TabStopType.LEFT, position: 440 }, { type: TabStopType.RIGHT, position: CONTENT_W, leader: LeaderType.DOT }] } },
      { id: "TOC2", name: "toc 2", basedOn: "Normal", next: "Normal", run: { font: BODY_FONT, size: 20, smallCaps: true },
        paragraph: { spacing: { before: 0, after: 40 }, indent: { left: 220 }, alignment: AlignmentType.LEFT,
          tabStops: [{ type: TabStopType.LEFT, position: 1060 }, { type: TabStopType.RIGHT, position: CONTENT_W, leader: LeaderType.DOT }] } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [
      { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 740, hanging: 360 } } } },
      { level: 1, format: LevelFormat.BULLET, text: "o", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1460, hanging: 360 } } } },
    ] },
    { reference: "numbers", levels: [
      { level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 740, hanging: 360 } } } },
    ] },
  ] },
  sections: [
    { properties: { page: { size: PAGE, margin: COVER_MARGIN } }, children: cover },
    { properties: { page: { size: PAGE, margin: MARGIN } },
      headers: { default: header() }, footers: { default: footer(false) },
      children: [...toc, ...frontBlocks] },
    { properties: { page: { size: PAGE, margin: MARGIN, pageNumbers: { start: 1 } } },
      headers: { default: header() }, footers: { default: footer(true) },
      children: mainBlocks },
  ],
});

fs.writeFileSync(OUTPUT, await Packer.toBuffer(doc));
console.log("wrote", path.relative(process.cwd(), OUTPUT));
