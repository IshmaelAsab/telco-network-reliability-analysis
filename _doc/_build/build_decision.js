// Builds the Decision Science walkthrough (.docx) for senior management.
// Inputs: ds_content.js (narrative), content.js (goals, objectives, hypotheses, review),
// model_catalog.json (TMDL), doc_data.json (verdicts), data_profiles.json + ds_images/data (data pages),
// ds_images/pages + ds_images/visuals.json (report screenshots and crops), ds_images/model (Desktop model view).
// Usage: node build_decision.js   then   finalise_docs.ps1 -Files _doc\Network_Reliability_Decision_Science_Report.docx
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, AlignmentType, HeadingLevel,
  LevelFormat, PageBreak, Header, Footer, PageNumber, TableOfContents, BorderStyle, TableLayoutType, ImageRun, SequentialIdentifier,
} = require("docx");
const C = require("./content");
const DS = require("./ds_content");

const HERE = __dirname;
const CAT = JSON.parse(fs.readFileSync(path.join(HERE, "model_catalog.json"), "utf8"));
const D = JSON.parse(fs.readFileSync(path.join(HERE, "doc_data.json"), "utf8"));
const PROF = JSON.parse(fs.readFileSync(path.join(HERE, "data_profiles.json"), "utf8"));
const VIS = JSON.parse(fs.readFileSync(path.join(HERE, "ds_images", "visuals.json"), "utf8"));
const DT = JSON.parse(fs.readFileSync(path.join(HERE, "ds_tables.json"), "utf8"));
const RED = "E60000", DARK = "4A4D4E", INK = "25282B", LIGHT = "F2F2F2", MID = "BEBEBE", WHITE = "FFFFFF", PALE = "FDECEC";
const FONT = "Arial";

// ---------------------------------------------------------------- helpers
function runs(text, base = {}) {
  const out = [];
  String(text).replace(/~95/g, String(CAT.measures.length)).split(/(`[^`]+`|\*\*[^*]+\*\*)/).forEach((part) => {
    if (!part) return;
    if (part.startsWith("`")) out.push(new TextRun({ text: part.slice(1, -1), font: "Consolas", size: (base.size || 21) - 2, color: base.color || INK }));
    else if (part.startsWith("**")) out.push(new TextRun({ ...base, text: part.slice(2, -2), bold: true }));
    else out.push(new TextRun({ ...base, text: part }));
  });
  return out;
}
const P = (t, o = {}) => new Paragraph({ children: runs(t, o.run || {}), spacing: { after: 120, line: 276 }, ...o.para });
const PK = (t) => new Paragraph({ children: runs(t), spacing: { after: 120, line: 276 }, keepNext: true });
const H1 = (t, br = true) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: br, children: [new TextRun(t)] });
const H2 = (t, br = false) => new Paragraph({ heading: HeadingLevel.HEADING_2, pageBreakBefore: br, children: [new TextRun(t)] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const bullets = (items) => items.map((t) => new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: runs(t), spacing: { after: 80, line: 276 } }));
const numbered = (items) => items.map((t) => new Paragraph({ numbering: { reference: "numbers", level: 0 }, children: runs(t), spacing: { after: 80, line: 276 } }));
const gap = () => new Paragraph({ children: [], spacing: { after: 100 } });
const box = (label, text, fill = LIGHT) => new Paragraph({
  shading: { fill, type: ShadingType.CLEAR, color: "auto" }, keepLines: true,
  border: { left: { style: BorderStyle.SINGLE, size: 24, color: RED, space: 8 } },
  spacing: { before: 80, after: 100, line: 276 }, indent: { left: 160, right: 160 },
  children: [new TextRun({ text: label + "  ", bold: true, color: RED }), ...runs(text)],
});
const border = { style: BorderStyle.SINGLE, size: 4, color: MID };
const borders = { top: border, bottom: border, left: border, right: border };
function table(headers, rows, widths, opts = {}) {
  const cell = (t, w, head, shade, bold) => new TableCell({ width: { size: w, type: WidthType.DXA }, borders,
    shading: { fill: head ? RED : shade, type: ShadingType.CLEAR, color: "auto" }, margins: { top: 50, bottom: 50, left: 90, right: 90 },
    children: [new Paragraph({ children: runs(String(t), { size: head ? 18 : (opts.size || 17), bold: head || bold, color: head ? WHITE : INK }), spacing: { after: 0 } })] });
  return new Table({ width: { size: widths.reduce((a, b) => a + b, 0), type: WidthType.DXA }, columnWidths: widths, layout: TableLayoutType.FIXED,
    rows: [new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, widths[i], true)) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, widths[i], false, ri % 2 ? LIGHT : WHITE, opts.boldFirst && i === 0)) }))] });
}
function imgSize(p) {
  const b = fs.readFileSync(p);
  if (b[0] === 0x89) return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), type: "png" };
  let i = 2; // JPEG: walk segments to the SOF marker
  while (i < b.length) { const m = b[i + 1], len = b.readUInt16BE(i + 2); if (m >= 0xc0 && m <= 0xc3) return { h: b.readUInt16BE(i + 5), w: b.readUInt16BE(i + 7), type: "jpg" }; i += 2 + len; }
  throw new Error("size? " + p);
}
function figure(file, caption, maxW = 640, maxH = 470) {
  const f = path.isAbsolute(file) ? file : path.join(HERE, file);
  if (!fs.existsSync(f)) return [P(`[missing image: ${path.basename(f)}]`, { run: { color: RED } })];
  const { w, h, type } = imgSize(f);
  let width = maxW, height = Math.round(maxW * h / w);
  if (height > maxH) { height = maxH; width = Math.round(maxH * w / h); }
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 100, after: 30 }, keepNext: true,
      children: [new ImageRun({ type, data: fs.readFileSync(f), transformation: { width, height } })] }),
    new Paragraph({ style: "Caption", alignment: AlignmentType.CENTER, spacing: { after: 160 },
      children: [new TextRun("Figure "), new SequentialIdentifier("Figure"), new TextRun(". " + caption)] }),
  ];
}
const verdict = Object.fromEntries(D.verdicts.map((v) => [v.id, v.verdict]));
const norm = (t) => String(t || "").replace(/''/g, "'");

// ---------------------------------------------------------------- cover, front, executive summary
const band = (text, size, bold) => new Paragraph({ shading: { fill: RED, type: ShadingType.CLEAR, color: "auto" }, spacing: { after: 0, line: 240 },
  children: [new TextRun({ text: text || " ", color: WHITE, size, bold, font: FONT })] });
const cover = [
  new Paragraph({ children: [], spacing: { before: 1500 } }),
  band("", 20), band("  " + DS.doc.title, 56, true), band("  " + DS.doc.subtitle, 30), band("", 20),
  new Paragraph({ children: [], spacing: { after: 400 } }),
  P("How the Power BI reliability solution turns network data into management decisions: the business impact, the data and model behind it, and a page-by-page walkthrough of the report.", { run: { size: 24, color: DARK } }),
  new Paragraph({ children: [], spacing: { after: 300 } }),
  ...figure(path.join(HERE, "ds_images", "pages", "Executive Overview.png"), "The Executive Overview page of the leadership report.", 620, 360),
  table(["Item", "Detail"], [["Version", DS.doc.version], ["Date", DS.doc.date], ["Audience", DS.doc.audience],
    ["Companion documents", "Solution Documentation (specification, dictionaries) and Solution Plan (phase log)"]], [2600, 7038], { boldFirst: true }),
  new Paragraph({ children: [new PageBreak()] }),
];
const front = [
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun("Contents")] }),
  new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun("List of Figures")] }),
  new TableOfContents("Figures", { hyperlink: true, captionLabelIncludingNumbers: "Figure" }),
  H1("Executive Summary"),
  P(DS.overview.purpose),
  H3("Decisions this tool informs"),
  table(["Decision", "Owner", "Where in the report", "What the evidence says now", "Expected impact"], DS.decisions, [2000, 1400, 1900, 2400, 1938], { boldFirst: true, size: 16 }),
  gap(),
  box("Bottom line.", "Reliability is driven first by load and second by two structurally weak towers (Oakland, Los Angeles); signalling latency gives early warning. Four decisions can start now: field engineering at the two weak towers, alerting on the consensus detector, capacity planning on the calibrated ETS upper bound, and overnight maintenance windows."),
];

// ---------------------------------------------------------------- 1 Solution Overview
const s1 = [
  H1("1. Solution Overview"),
  H2("1.1 The Business Problem"), ...bullets(DS.overview.problem),
  H2("1.2 Goals"), table(["Goal", "What success looks like"], C.overview.goals, [2400, 7238], { boldFirst: true }), gap(),
  H2("1.3 Objectives"), ...numbered(C.overview.objectives),
  H2("1.4 Hypotheses and What the Data Decided"),
  PK("Each hypothesis was tested against a decision rule fixed before the analysis."),
  table(["ID", "Hypothesis", "Verdict"], C.overview.hypotheses.map(([id, h]) => [id, h, verdict[id] || "—"]), [700, 7138, 1800], { boldFirst: true }), gap(),
  H2("1.5 From Data to Decision"),
  PK("The report is organised as an analytics ladder: each step adds a question a leader can act on."),
  table(["Step", "Question", "Report pages", "Evidence used"], DS.overview.ladder, [1400, 2300, 3100, 2838], { boldFirst: true }),
];

// ---------------------------------------------------------------- 2 Review
const s2 = [
  H1("2. Review"),
  H2("2.1 Context"), ...C.review.context.map((t) => P(t)),
  H2("2.2 Decision-Science Principles Applied"),
  table(["Principle", "Why it matters for management"], DS.review.concepts, [2200, 7438], { boldFirst: true }), gap(),
  H2("2.3 Practical Relevance"), table(["Concept", "Why it matters here"], C.review.practical, [2400, 7238], { boldFirst: true }),
];

// ---------------------------------------------------------------- 3 Methodology: techniques, model, data
const techniques = [
  ["Laney p'-control charts", "Is a daily change real or normal variation?", "Reliability & Call Quality"],
  ["Wilson confidence intervals, chi-square, z-scores", "Are tower differences statistically real?", "Reliability & Call Quality"],
  ["Binomial GLM (load-adjusted reliability)", "Is a tower weak, or just busy?", "Towers & Geography, Executive Overview"],
  ["MSTL decomposition, seasonal strength", "When is demand highest; what is trend vs rhythm?", "Traffic & Time Intelligence"],
  ["Time intelligence (same day last week, like-for-like month, rolling 7 days)", "Is demand growing once the weekly rhythm is removed?", "Traffic & Time Intelligence"],
  ["Rolling-origin back-test, Diebold-Mariano, conformal calibration", "Which forecast can we plan on, and with what margin?", "Forecast & Capacity, Statistical Insights"],
  ["Clean p99 capacity baseline, what-if multiplier", "Will a tower run short next week?", "Forecast & Capacity"],
  ["Six anomaly detectors + consensus, scored on an incident log", "Which alerts deserve a response, and who responds?", "Anomaly Detection & Alerts"],
  ["Logistic model of drops on signalling time", "Is the control plane causing failures?", "Signalling (PCMD)"],
  ["Weighted risk score with sensitivity test", "Which towers come first?", "Executive Overview, Tower Detail"],
  ["Independent re-computation of all measures (1e-9)", "Can leadership trust every number?", "All pages"],
];
const dataOrder = ["Network Hourly", "Network Minute", "Network Daily", "Call Outcomes Hourly", "Signalling Hourly", "Forecast Hourly (Prophet)", "Incident Log",
  "Tower Scorecard", "Anomaly Log", "ETS Forecast Hourly", "Python reference tables"];
const s3 = [
  H1("3. Methodology"),
  H2("3.1 Analysis Techniques and the Decisions They Support"),
  table(["Technique", "Management question", "Report page"], techniques, [3600, 3600, 2438], { boldFirst: true }), gap(),
  H2("3.2 The Semantic Model", true),
  P(`One governed model feeds every page: ${CAT.tables.length} tables, ${CAT.measures.length} measures and ${CAT.relationships.length} relationships. Three shared dimensions (Date, Time, Tower) filter six gold fact tables and four Python analytics tables, so a slicer on any page filters every number consistently. Every measure is defined once, documented, and was re-computed independently in Python (${D.validation.measures_passing}/${D.validation.measures} measures, ${Number(D.validation.cells_passed).toLocaleString("en-GB")} values matched).`),
  ...figure(path.join(HERE, "ds_images", "model", "model_overview.jpg"), "The semantic model in Power BI Desktop (Model view, whole model).", 640, 260),
  ...figure(path.join(HERE, "ds_images", "model", "model_upper.jpg"), "Model view close-up: Time, Date and the hourly facts with their one-to-many relationships.", 640, 260),
  ...figure(path.join(HERE, "ds_images", "model", "model_lower.jpg"), "Model view close-up: Tower with its facts, the Python tables and the disconnected parameter and utility tables.", 640, 260),
  ...figure(path.join(HERE, "diagrams", "star_schema.png"), "Star schema drawn from the saved model definition (TMDL): how each table joins the shared dimensions.", 640, 380),
  box("Why the design matters.", "Shared dimensions mean a tower or date chosen on any page filters forecasts, alerts, risk scores and raw traffic together, so leaders always compare like with like. Measures live in one table with numbered folders, so the definition of \"drop rate\" is the same everywhere."),
  H2("3.3 About the Data", true),
  P("The data covers 1 April to 26 May 2023 for six California towers. It is simulated with four injected incidents, so every detector and test can be scored against a known truth. The pipeline cleans raw events (bronze) into validated records (silver) and aggregates them into the gold tables below. The Python notebooks add the analytics tables."),
];
dataOrder.forEach((name) => {
  const p = PROF[name]; if (!p) return;
  s3.push(H3(name));
  s3.push(P(`**Source:** ${p.file}.  **Grain:** ${p.grain}.  **Size:** ${Number(p.rows).toLocaleString("en-GB")} rows${p.columns ? `, ${p.columns} columns` : ""}.  **Period:** ${p.period}.`, { run: { size: 19 } }));
  s3.push(...bullets(p.facts));
  s3.push(...figure(path.join(HERE, p.chart), `${name}: ${name === "Python reference tables" ? "anomaly detectors scored against the incident log" : "profile"}.`, 560, 210));
  if (p.chart2) s3.push(...figure(path.join(HERE, p.chart2), "Forecast models ranked by out-of-sample error.", 560, 190));
  if (p.sample) {
    const w = Math.floor(9638 / p.sample.columns.length);
    s3.push(table(p.sample.columns, p.sample.rows, p.sample.columns.map(() => w), { size: 15 }));
  }
  s3.push(box("Decisions it supports.", p.use));
});

// ---------------------------------------------------------------- 4 Analysis & Insights (page by page)
const pageOrder = D.pages.map((p) => p.name);
const s4 = [
  H1("4. Analysis and Insights"),
  P("A page-by-page walkthrough of the leadership report. For each page: the decision it informs and its owner, then each visual with **what it shows now** and **the decision or action it supports**. Figures are for all towers over the full period unless stated; every number comes from the report itself."),
  H3("How to use the report"),
  ...bullets([
    "Navigate with the page tabs. Month and Tower slicers in the red band stay in step across pages.",
    "Right-click any tower and choose Drill through > Tower Detail for a one-tower action page.",
    "Every visual title is the question it answers; hover for exact values. What-if sliders (drop-rate threshold, capacity multiplier) update the page instantly.",
  ]),
];
pageOrder.forEach((pg, i) => {
  const cfg = DS.pages[pg] || { notes: {} };
  const safe = pg.replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "");
  s4.push(H2(`4.${i + 1} ${pg}`, true));
  s4.push(...figure(path.join(HERE, "ds_images", "pages", pg + ".png"), `${pg} page, full view.`, 640, 330));
  const meta = D.pages.find((p) => p.name === pg);
  if (meta && meta.headline) s4.push(box("Page headline.", meta.headline, PALE));
  s4.push(table(["Decision this page informs", "Owner"], [[cfg.decision || "", cfg.owner || ""]], [6638, 3000], { size: 18 }), gap());
  const vis = VIS.filter((v) => v.page === pg && v.type !== "band").sort((a, b) => a.y - b.y || a.x - b.x);
  vis.forEach((v) => {
    const title = v.type === "kpiStrip" ? "KPI strip" : norm(v.title);
    const note = cfg.notes[title] || cfg.notes[norm(title)];
    s4.push(H3(title === "KPI strip" ? "KPI strip" : title));
    const maxH = v.type === "kpiStrip" ? 90 : (v.type === "tableEx" ? 300 : 260);
    s4.push(...figure(path.join(HERE, v.file), `${pg}: ${title === "KPI strip" ? "KPI strip" : title}`, 620, maxH));
    const dt = DT[title];
    if (dt) {  // wide table: the same values as a readable document table
      s4.push(new Paragraph({ children: runs("**Table values** (from the report):", { size: 18, color: DARK }), spacing: { after: 60 }, keepNext: true }));
      s4.push(table(dt.columns, dt.rows, dt.widths, { boldFirst: true, size: 16 }));
      if (dt.note) s4.push(P(dt.note, { run: { italics: true, color: DARK, size: 17 } }));
      s4.push(gap());
    }
    if (note) { s4.push(box("What it shows now.", note[0])); s4.push(box("Decision / action.", note[1], PALE)); }
  });
  if (pg === "Tower Detail") {
    const la = D.towers.find((t) => t.Tower === "Los Angeles");
    s4.push(H3("Example: what the page shows for Los Angeles"));
    s4.push(table(["Item", "Los Angeles"], [
      ["Tower Risk Score / tier", `${Math.round(la.risk_score)} ${la.risk_tier}`],
      ["Load-adjusted reliability gap", `+${(100 * la.reliability_gap).toFixed(1)}% (drops above what its load explains)`],
      ["Capacity status", String(la.status)],
      ["Recommended actions", la.recommended_actions],
      ["Next maintenance window", `${String(la.next_maintenance_start).slice(0, 16)} to ${String(la.next_maintenance_end).slice(11, 16)}`],
    ], [3000, 6638], { boldFirst: true }));
    s4.push(P("Values from the Tower Scorecard table that the page reads when it is opened for Los Angeles by drill-through.", { run: { italics: true, color: DARK, size: 18 } }));
  }
});

// ---------------------------------------------------------------- 5 Findings & Conclusion
const s5 = [
  H1("5. Findings and Conclusion"),
  H2("5.1 Key Findings"), ...bullets(C.findings.early),
  H2("5.2 Expected Business Impact"),
  table(["Lever", "Evidence and size of the effect", "Business outcome"], DS.impact, [2100, 5138, 2400], { boldFirst: true }), gap(),
  P("Impact sizes are estimates from eight weeks of simulated data; they show the order of magnitude to expect and should be re-measured on production telemetry.", { run: { italics: true, color: DARK, size: 18 } }),
  H2("5.3 Strategic Decisions This Tool Informs"),
  table(["Decision", "Owner", "Evidence in the report", "Recommendation now", "Expected impact"], DS.decisions, [2000, 1400, 1900, 2400, 1938], { boldFirst: true, size: 16 }), gap(),
  H2("5.4 Decision Calendar"),
  table(["Cadence", "Forum", "Use"], DS.calendar, [1400, 2200, 6038], { boldFirst: true }), gap(),
  H2("5.5 Conclusion"), ...DS.conclusion.map((t) => P(t)),
  H2("5.6 Limits to Keep in Mind"), ...bullets([
    "The data is simulated; effect sizes reflect the simulation design.",
    "Capacity is an assumption (1.25 x the clean busy-hour baseline), not engineering data.",
    "Eight weeks of history: weekly and daily patterns are reliable; monthly and seasonal ones are not yet visible.",
    "Detector precision is scored on four incidents; thresholds should be re-tuned as more real incidents are logged.",
  ]),
];

// ---------------------------------------------------------------- document
const doc = new Document({
  creator: "Network Analytics", title: `${DS.doc.title} — ${DS.doc.subtitle}`,
  styles: {
    default: { document: { run: { font: FONT, size: 21, color: INK } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 40, bold: true, color: RED }, paragraph: { spacing: { before: 0, after: 240 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 36, bold: true, color: RED }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true, outlineLevel: 0, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: RED, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 28, bold: true, color: DARK }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 22, bold: true, color: RED }, paragraph: { spacing: { before: 200, after: 60 }, keepNext: true, outlineLevel: 2 } },
      { id: "Caption", name: "Caption", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 17, italics: true, color: DARK }, paragraph: { spacing: { before: 0, after: 160 } } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "■", alignment: AlignmentType.LEFT, style: { run: { color: RED, size: 14 }, paragraph: { indent: { left: 400, hanging: 280 } } } }] },
    { reference: "numbers", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { run: { color: RED, bold: true }, paragraph: { indent: { left: 400, hanging: 320 } } } }] },
  ] },
  features: { updateFields: true },
  sections: [
    { properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } }, children: cover },
    {
      properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1300, bottom: 1134, left: 1134, right: 1134 } } },
      headers: { default: new Header({ children: [new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: RED, space: 4 } }, children: [
        new TextRun({ text: DS.doc.title, bold: true, color: RED, size: 16 }), new TextRun({ text: `   |   ${DS.doc.subtitle}`, color: DARK, size: 16 })] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
        new TextRun({ text: "Page ", color: DARK, size: 16 }), new TextRun({ children: [PageNumber.CURRENT], color: DARK, size: 16 }),
        new TextRun({ text: " of ", color: DARK, size: 16 }), new TextRun({ children: [PageNumber.TOTAL_PAGES], color: DARK, size: 16 })] })] }) },
      children: [...front, ...s1, ...s2, ...s3, ...s4, ...s5],
    },
  ],
});
const out = path.resolve(HERE, "..", "Network_Reliability_Decision_Science_Report.docx");
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(out, buf); console.log("Wrote", out); });
