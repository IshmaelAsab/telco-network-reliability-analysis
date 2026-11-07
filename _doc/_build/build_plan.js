// Builds the living Solution Plan .docx from content.js
// Usage: node build_plan.js
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, LevelFormat, PageBreak, Header, Footer, PageNumber,
  TableOfContents, BorderStyle, TableLayoutType, ImageRun,
} = require("docx");
const C = require("./content");

// Brand palette (red-led corporate theme)
const RED = "E60000", DARK = "4A4D4E", INK = "25282B", LIGHT = "F2F2F2", MID = "BEBEBE", WHITE = "FFFFFF";
const FONT = "Arial";
const W = 9638; // A4 content width in DXA with 2 cm margins

// Model catalogue extracted from the saved TMDL (run extract_tmdl.py first); falls back to the planned list.
const catPath = path.join(__dirname, "model_catalog.json");
const CAT = fs.existsSync(catPath) ? JSON.parse(fs.readFileSync(catPath, "utf8")) : null;
const builtMeasures = CAT
  ? CAT.measures.map((m, i) => ({ ...m, i })).sort((a, b) => a.displayFolder.localeCompare(b.displayFolder) || a.i - b.i)
      .map((m) => [m.displayFolder, m.name + (m.isHidden ? " (hidden)" : ""), m.description, m.formatString || "Text"])
  : C.measures;
const nMeasures = builtMeasures.length;
const tableRoles = {
  Date: "Dimension", Time: "Dimension", Tower: "Dimension", "Network Hourly": "Fact", "Network Minute": "Fact", "Network Daily": "Fact",
  "Forecast Hourly": "Fact", "Call Outcomes Hourly": "Fact", "Signalling Hourly": "Fact", "Incident Log": "Reference",
  "Drop Rate Threshold": "Parameter", "Capacity Multiplier": "Parameter", "Metric Selector": "Field parameter", _Measures: "Measures",
  "Tower Scorecard": "Python (1:1 Tower)", "Anomaly Log": "Python fact", "ETS Forecast Hourly": "Python fact", "Maintenance Windows": "Python fact",
  "Hypothesis Verdicts": "Python utility", "Detector Scorecard": "Python utility", "Forecast Model Summary": "Python utility",
};
const builtTables = CAT ? CAT.tables.map((t) => [t.name, tableRoles[t.name] || "", String(t.columnCount), t.description]) : C.targetModel;
const clean = (s) => s.replace(/'/g, "");
// Phase 2 validation results (from _daxValidation/results)
const resDir = path.resolve(__dirname, "..", "..", "_daxValidation", "results");
const readCsv = (f) => {
  const p = path.join(resDir, f);
  if (!fs.existsSync(p)) return [];
  const rows = [];
  const text = fs.readFileSync(p, "utf8").replace(/\r/g, "");
  let row = [], cur = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"' && text[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') q = false; else cur += ch; }
    else if (ch === '"') q = true; else if (ch === ",") { row.push(cur); cur = ""; } else if (ch === "\n") { row.push(cur); rows.push(row); row = []; cur = ""; } else cur += ch;
  }
  if (cur || row.length) { row.push(cur); rows.push(row); }
  const head = rows.shift() || [];
  return rows.filter((r) => r.length === head.length).map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])));
};
const VAL = fs.existsSync(path.join(resDir, "summary.json")) ? JSON.parse(fs.readFileSync(path.join(resDir, "summary.json"), "utf8")) : null;
const valFolders = readCsv("scorecard_by_folder.csv").map((r) => [r.folder, r.measures, r.passed, Number(r.cells).toLocaleString("en-GB")]);
const valGrains = readCsv("scorecard_by_grain.csv").map((r) => [r.grain, r.rows, Number(r.cells_tested).toLocaleString("en-GB"), (100 * Number(r.pass_rate)).toFixed(1) + "%"]);
const valFixes = readCsv("remediation_log.csv").map((r) => [r.id, r.measure, r.classification, r.cause, r.fix]);
// Phase 3 analytics results (from _PythonNotebook/outputs and images)
const nbDir = path.resolve(__dirname, "..", "..", "_PythonNotebook");
const readCsvAt = (p) => { const save = resDirRef.dir; resDirRef.dir = path.dirname(p); const r = readCsvGeneric(p); resDirRef.dir = save; return r; };
const resDirRef = { dir: "" };
function readCsvGeneric(p) {
  if (!fs.existsSync(p)) return [];
  const text = fs.readFileSync(p, "utf8").replace(/\r/g, "");
  const rows = []; let row = [], cur = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"' && text[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') q = false; else cur += ch; }
    else if (ch === '"') q = true; else if (ch === ",") { row.push(cur); cur = ""; } else if (ch === "\n") { row.push(cur); rows.push(row); row = []; cur = ""; } else cur += ch;
  }
  if (cur || row.length) { row.push(cur); rows.push(row); }
  const head = rows.shift() || [];
  return rows.filter((r) => r.length === head.length).map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])));
}
const verdictRows = readCsvGeneric(path.join(nbDir, "outputs", "hypothesis_verdicts.csv")).map((r) => [r.id, r.hypothesis, r.verdict, r.evidence]);
const detRows = readCsvGeneric(path.join(nbDir, "outputs", "detector_scorecard.csv")).map((r) => [r.detector, (100 * Number(r.precision)).toFixed(1) + "%",
  r.incidents_detected + " / 4", Number(r.false_flags_per_week).toFixed(1), (100 * Number(r.incident_hours_flagged)).toFixed(1) + "%"]);
const riskRows = readCsvGeneric(path.join(nbDir, "outputs", "tower_scorecard.csv")).sort((a, b) => Number(b.risk_score) - Number(a.risk_score))
  .map((r) => [r.Tower, Number(r.risk_score).toFixed(0) + " " + r.risk_tier, (100 * Number(r.util_p99_based)).toFixed(1) + "%", r.recommended_actions]);
function pngSize(p) { const b = fs.readFileSync(p); return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) }; }
function figure(name, caption) {
  const p = path.join(nbDir, "images", name);
  if (!fs.existsSync(p)) return [];
  const { w, h } = pngSize(p); const width = 620;
  return [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 }, keepNext: true,
            children: [new ImageRun({ type: "png", data: fs.readFileSync(p), transformation: { width, height: Math.round(width * h / w) } })] }),
          P(caption, { run: { size: 17, italics: true, color: DARK }, para: { alignment: AlignmentType.CENTER } })];
}
const builtRels = CAT ? CAT.relationships.map((r) => [clean(r.fromColumn), clean(r.toColumn), r.fromCardinality === "one" ? "One-to-one" : "Many-to-one", r.crossFilteringBehavior === "bothDirections" ? "Both" : "Single"]) : [];
const fill = (s) => s.replace(/~95/g, String(nMeasures));

// Inline formatting: `code` and **bold**
function runs(text, base = {}) {
  const out = [];
  fill(text).split(/(`[^`]+`|\*\*[^*]+\*\*)/).forEach((part) => {
    if (!part) return;
    if (part.startsWith("`")) out.push(new TextRun({ text: part.slice(1, -1), font: "Consolas", size: (base.size || 21) - 2, color: base.color || INK }));
    else if (part.startsWith("**")) out.push(new TextRun({ ...base, text: part.slice(2, -2), bold: true }));
    else out.push(new TextRun({ ...base, text: part }));
  });
  return out;
}
const PK = (text) => new Paragraph({ children: runs(text), spacing: { after: 120, line: 276 }, keepNext: true });
const P = (text, opts = {}) => new Paragraph({ children: runs(text, opts.run || {}), spacing: { after: 120, line: 276 }, ...opts.para });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const bullets = (items) => items.map((t) => new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: runs(t), spacing: { after: 80, line: 276 } }));
const numbered = (items, ref = "numbers") => items.map((t) => new Paragraph({ numbering: { reference: ref, level: 0 }, children: runs(t), spacing: { after: 80, line: 276 } }));

const border = { style: BorderStyle.SINGLE, size: 4, color: MID };
const borders = { top: border, bottom: border, left: border, right: border };

function table(headers, rows, widths, opts = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const mk = (text, w, isHead, shade, bold) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders,
    shading: { fill: isHead ? RED : shade, type: ShadingType.CLEAR, color: "auto" },
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({ children: runs(String(text), { size: isHead ? 19 : 18, bold: isHead || bold, color: isHead ? WHITE : INK }), spacing: { after: 0 } })],
  });
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths, layout: TableLayoutType.FIXED,
    rows: [
      new TableRow({ tableHeader: true, children: headers.map((h, i) => mk(h, widths[i], true)) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((c, i) => mk(c, widths[i], false, ri % 2 ? LIGHT : WHITE, opts.boldFirst && i === 0)) })),
    ],
  });
}
const gap = () => new Paragraph({ children: [], spacing: { after: 120 } });
const callout = (title, text) => new Paragraph({
  shading: { fill: LIGHT, type: ShadingType.CLEAR, color: "auto" },
  border: { left: { style: BorderStyle.SINGLE, size: 24, color: RED, space: 8 } },
  spacing: { before: 120, after: 160, line: 276 }, indent: { left: 160, right: 160 },
  children: [new TextRun({ text: title + "  ", bold: true, color: RED }), ...runs(text)],
});

// ---------------- Cover ----------------
const band = (text, size, opts = {}) => new Paragraph({
  shading: { fill: RED, type: ShadingType.CLEAR, color: "auto" }, spacing: { after: 0, line: 240 }, indent: { left: 0 },
  children: text ? [new TextRun({ text, color: WHITE, size, bold: opts.bold, font: FONT })] : [new TextRun({ text: " ", size })], ...opts.para,
});
const cover = [
  new Paragraph({ children: [], spacing: { before: 1800 } }),
  band("", 20), band("  " + C.docControl.title, 56, { bold: true }), band("  " + C.docControl.subtitle, 30), band("", 20),
  new Paragraph({ children: [], spacing: { after: 600 } }),
  P("Power BI semantic model and leadership report, with Python validation and analytics notebooks.", { run: { size: 24, color: DARK } }),
  new Paragraph({ children: [], spacing: { after: 400 } }),
  table(["Item", "Detail"], [
    ["Version", C.docControl.version], ["Date", C.docControl.date], ["Status", C.docControl.status],
    ["Owner", C.docControl.owner], ["Document type", "Living document — updated at the end of every phase"],
  ], [2600, 7038], { boldFirst: true }),
  new Paragraph({ children: [new PageBreak()] }),
];

// ---------------- Front matter ----------------
const front = [
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun("Contents")] }),
  new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }),
  new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: false, spacing: { before: 360, after: 200 }, children: [new TextRun("Document Control")] }),
  H3("Phase Tracker"),
  PK("Status of each phase. This table is updated at every phase gate."),
  table(["Phase", "Name", "Status", "Notes"], C.phaseTracker, [900, 3700, 1500, 3538]),
  gap(),
  H3("Change Log"),
  table(["Version", "Date", "Change", "Phase"], C.docControl.changeLog, [1000, 1500, 5938, 1200]),
  gap(),
  H3("At a Glance"),
  table(["Fact", "Value"], [
    ["Data window", C.facts.window], ["Towers", String(C.facts.towers)], ["CDR records", C.facts.records],
    ["Drop / miss / answer rate", `${C.facts.dropRate} / ${C.facts.missRate} / ${C.facts.answerRate}`],
    ["Forecast horizon", C.facts.forecastHorizon], ["Current anomaly flags", C.facts.anomalies],
    ["Measures (as built)", `${nMeasures} in 12 display folders`], ["Planned report pages", `${C.pages.length}`],
    ["Planned notebooks", `${C.notebooks.length} analytics + 1 DAX validation`],
  ], [3000, 6638], { boldFirst: true }),
];

// ---------------- Section 1 ----------------
const s1 = [
  H1("1. Solution Overview"),
  H2("1.1 Introduction"), ...C.overview.intro.map((t) => P(t)),
  H2("1.2 Business Problem"), ...bullets(C.overview.problem),
  H2("1.3 Goals"), table(["Goal", "What success looks like"], C.overview.goals, [2400, 7238], { boldFirst: true }), gap(),
  H2("1.4 Objectives"), ...numbered(C.overview.objectives),
  H2("1.5 Hypotheses"),
  PK("Each hypothesis is tested in the Python notebooks and labelled Supported, Partly Supported or Rejected."),
  table(["ID", "Hypothesis", "How it will be tested"], C.overview.hypotheses, [700, 4600, 4338], { boldFirst: true }),
];

// ---------------- Section 2 ----------------
const s2 = [
  H1("2. Review"),
  H2("2.1 Context"), ...C.review.context.map((t) => P(t)),
  H2("2.2 Practical Relevance"), table(["Concept", "Why it matters here"], C.review.practical, [2400, 7238], { boldFirst: true }), gap(),
  H2("2.3 Asset Review"), PK(C.review.audit.intro),
  table(["Asset", "What exists", "Gaps / observations"], C.review.audit.rows, [1700, 4100, 3838], { boldFirst: true }), gap(),
  H2("2.4 Data Profile"), ...bullets(C.review.dataFindings),
  callout("Data note.", "The data is simulated (ETL v3). Effects and incidents were injected on purpose so the analytics can be tested against a known ground truth. The solution is designed to run unchanged on production telemetry."),
];

// ---------------- Section 3 ----------------
const s3 = [
  H1("3. Methodology"),
  H2("3.1 Analysis Pillars"),
  PK("The measures, notebooks and report pages are organised into the following pillars (they become the numbered display folders)."),
  table(["Folder", "Pillar", "Focus"], [
    ["00", "Narrative", "Dynamic headline text"], ["01", "Volume & Traffic", "Records, calls, texts, busy hour"],
    ["02", "Reliability", "Drop, miss, answer and failure rates; thresholds"], ["03", "Service Mix", "Call vs text"],
    ["04", "Towers & Geography", "Ranking, share, concentration"], ["05", "Time Intelligence", "DoD, WoW, rolling, to-date, intraday"],
    ["06", "Forecast & Capacity", "Forecast, accuracy, headroom"], ["07", "Anomaly Detection", "Above/below range, importance"],
    ["08", "Statistics", "Confidence intervals, control limits, dispersion"], ["09", "Signalling (PCMD)", "Procedure volume and duration"],
    ["10", "Python Analytics", "Risk scores, benchmarked models (Phase 4)"], ["99", "Helpers", "Parameters, titles, sort keys"],
  ], [900, 2700, 6038]), gap(),
  H2("3.2 Time Intelligence Methods"), table(["Method", "Application"], C.methodology.ti, [2600, 7038], { boldFirst: true }), gap(),
  H2("3.3 Time Series Analysis Methods"), table(["Method", "Application"], C.methodology.ts, [2600, 7038], { boldFirst: true }), gap(),
  H2("3.4 Statistical Methods"), ...bullets(C.methodology.stats),
  H2("3.5 Analytics Techniques Catalogue"),
  PK("Priority: P1 = core deliverable, P2 = planned, P3 = if time and data allow."),
  table(["Technique", "Purpose", "Data needed", "Tool", "Priority"], C.techniques, [2400, 3000, 1900, 1400, 938], { boldFirst: true }),
];

// ---------------- Section 4 ----------------
const s4 = [
  H1("4. Analysis & Insights"),
  H2("4.1 Report Page Standards"), ...bullets(C.pageStandards),
  H2("4.2 Proposed Report Pages"),
  table(["#", "Page", "Layout and core visuals", "Question it answers"], C.pages, [500, 1900, 4538, 2700]), gap(),
  H2("4.3 Walkthrough"),
  P("A leader opens **Executive Overview** for the network position and headline narrative. If drop rate or anomalies move, they go to **Reliability & Call Quality** to see whether the change is outside control limits, then **Towers & Geography** to locate it. **Traffic & Time Intelligence** shows whether the change follows demand. **Forecast & Capacity** and **Anomaly Detection** show what is coming and what is out of pattern now. **Statistical Insights** gives the evidence and recommended actions, and any tower can be opened in **Tower Drill-through**."),
];

// ---------------- Section 5 ----------------
const s5 = [
  H1("5. Findings & Conclusion"),
  H2("5.1 Expected Outcomes"), table(["Outcome", "Value to the business"], C.findings.outcomes, [2600, 7038], { boldFirst: true }), gap(),
  H2("5.2 Key Findings (verified in Phase 3)"), ...bullets(C.findings.early),
  H2("5.3 Strategic Summary"), P(C.findings.conclusion),
  P("Figures in this section come from the executed notebooks in _PythonNotebook (key-results cells); verdicts are listed in section 6.10.", { run: { italics: true, color: DARK } }),
];

// ---------------- Section 6 ----------------
const s6 = [
  H1("6. Technical Specifications"),
  H2("6.1 Current Gold Columns"), table(["Table", "Column", "Type", "Description"], C.goldColumns, [2300, 2600, 1500, 3238]), gap(),
  H2("6.2 Semantic Model (as built)"),
  PK("Extracted from the saved TMDL files. Import mode; every source path comes from the Gold Folder parameter; auto date/time is off; implicit measures are discouraged."),
  table(["Table", "Role", "Columns", "Description"], builtTables, [2000, 1300, 1150, 5188], { boldFirst: true }), gap(),
  H3("Relationships"),
  table(["From (many)", "To (one)", "Cardinality", "Filter"], builtRels, [3600, 2600, 1800, 1638]), gap(),
  H2("6.3 Measure Catalogue"),
  PK(`${nMeasures} measures in the _Measures table, extracted from TMDL. Legacy and reference logic sits in labelled subfolders. Full DAX expressions are in the Phase 6 data dictionary.`),
  table(["Folder", "Measure", "Description", "Format"], builtMeasures, [1900, 2450, 4188, 1100]), gap(),
  H2("6.4 Python Notebooks"), table(["Notebook", "Content"], C.notebooks, [3000, 6638], { boldFirst: true }), gap(),
  H2("6.5 Folder Structure"), table(["Folder", "Contents"], C.folders, [2800, 6838], { boldFirst: true }), gap(),
  H2("6.6 Implementation Roadmap"), table(["Phase", "Name", "Deliverables", "Done when"], C.roadmap, [950, 1700, 4388, 2600]),
  P("Each phase ends at an approval gate: work does not start on the next phase until the current one is signed off."),
  H2("6.7 Technical Standards"), table(["Area", "Standard"], C.standards, [2000, 7638], { boldFirst: true }), gap(),
  H2("6.8 Risks & Mitigations"), table(["Risk", "Impact", "Mitigation"], C.risks, [2400, 900, 6338], { boldFirst: true }),
  ...(VAL ? [
    H2("6.9 DAX Validation Results (Phases 2 and 4)"),
    PK(`Run ${VAL.run_at.replace("T", " ")} against references exported ${VAL.reference_exported_at.replace("T", " ")}. ${VAL.measures_passing} of ${VAL.measures} measures and ${VAL.cells_passed.toLocaleString("en-GB")} of ${VAL.cells_tested.toLocaleString("en-GB")} cells match across ${VAL.grains} grains at a tolerance of 1e-9 (largest difference ${VAL.max_abs_diff.toExponential(1)}). DAX logic bugs found: ${VAL.dax_logic_bugs}.`),
    callout("Method.", "Power BI values are exported by script (export_reference.ps1) with a SHA-256 manifest. dax_engine.py rebuilds every table with the Power Query rules and re-implements each measure with DAX semantics; 00_dax_validation.ipynb reconciles every cell."),
    H3("By display folder"), table(["Folder", "Measures", "Passed", "Cells tested"], valFolders, [3400, 1800, 1800, 2638]), gap(),
    H3("By grain"), table(["Grain", "Rows", "Cells tested", "Pass rate"], valGrains, [3800, 1500, 2300, 2038]), gap(),
    H3("Engine behaviours found and fixed"), table(["#", "Measure", "Type", "Cause", "Fix"], valFixes, [500, 2000, 1500, 3000, 2638]),
  ] : []),
  ...(verdictRows.length ? [
    H2("6.10 Python Analytics Results (Phase 3)"),
    PK("Eight notebooks in _PythonNotebook ran top to bottom with zero errors. Every verdict below was decided by a rule fixed before testing and is written from the notebook's key-results cell."),
    table(["ID", "Hypothesis", "Verdict", "Evidence"], verdictRows, [600, 2500, 1300, 5238], { boldFirst: true }), gap(),
    H3("Anomaly detectors scored against the incident log"),
    table(["Detector", "Precision", "Incidents caught", "False flags / week", "Incident hours flagged"], detRows, [2900, 1300, 1600, 1900, 1938], { boldFirst: true }), gap(),
    H3("Tower risk and recommended actions"),
    table(["Tower", "Risk", "Busy-hour utilisation (upper bound)", "Recommended actions"], riskRows, [1500, 1300, 1800, 5038], { boldFirst: true }), gap(),
    ...figure("03_drop_rate_by_load_decile.png", "Figure 1. Drop rate by load decile, every tower (notebook 03)."),
    ...figure("05_benchmark_wape_coverage.png", "Figure 2. Out-of-sample forecast benchmark (notebook 05)."),
    ...figure("06_detector_incident_matrix.png", "Figure 3. Which detector catches which incident, and how fast (notebook 06)."),
    ...figure("08_tower_risk_score.png", "Figure 4. Tower risk score and its components (notebook 08)."),
  ] : []),
];

// ---------------- Section 7 ----------------
const s7 = [
  H1("7. Open Questions & Sign-Off"),
  H2("7.1 Open Questions & Decisions"), PK("All questions were resolved at sign-off on 7 November 2026."),
  table(["#", "Topic", "Decision", "Status"], C.openQuestions, [600, 1700, 5838, 1500], { boldFirst: true }), gap(),
  H2("7.2 Approval"), PK("By signing, approvers accept this plan as the basis for implementation."),
  table(["Role", "Name", "Decision", "Date"], C.signoff, [3000, 2600, 2200, 1838]),
];

const doc = new Document({
  creator: C.docControl.owner, title: `${C.docControl.title} — ${C.docControl.subtitle}`,
  styles: {
    default: { document: { run: { font: FONT, size: 21, color: INK } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 40, bold: true, color: RED }, paragraph: { spacing: { before: 0, after: 240 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 36, bold: true, color: RED }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true, outlineLevel: 0, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: RED, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 26, bold: true, color: DARK }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 22, bold: true, color: RED }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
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
        new TextRun({ text: C.docControl.title, bold: true, color: RED, size: 16 }), new TextRun({ text: `   |   Solution Plan v${C.docControl.version}   |   ${C.docControl.status}`, color: DARK, size: 16 }) ] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
        new TextRun({ text: "Page ", color: DARK, size: 16 }), new TextRun({ children: [PageNumber.CURRENT], color: DARK, size: 16 }),
        new TextRun({ text: " of ", color: DARK, size: 16 }), new TextRun({ children: [PageNumber.TOTAL_PAGES], color: DARK, size: 16 }) ] })] }) },
      children: [...front, ...s1, ...s2, ...s3, ...s4, ...s5, ...s6, ...s7],
    },
  ],
});

const out = path.resolve(__dirname, "..", "Network_Reliability_Solution_Plan.docx");
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(out, buf); console.log("Wrote", out, `(${nMeasures} measures)`); });
