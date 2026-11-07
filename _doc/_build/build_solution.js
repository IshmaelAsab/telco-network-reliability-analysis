// Builds the master Solution Documentation (.docx) for Phase 6.
// Inputs (all generated from project files, never typed from memory):
//   model_catalog.json  - extract_tmdl.py (saved TMDL)
//   doc_data.json       - prepare_doc_data.py (spec, notebooks, outputs, validation, manifest)
//   diagrams/*.png      - make_diagrams.py;  report_images/*.png - Power BI Desktop screenshots
//   content.js          - living plan narrative (Phases 0-5);  solution_content.js - Phase 6 narrative
// Usage: node build_solution.js   (then finalise_docs.ps1 updates fields in Word and exports PDF)
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, AlignmentType,
  HeadingLevel, LevelFormat, PageBreak, Header, Footer, PageNumber, TableOfContents, BorderStyle, TableLayoutType,
  ImageRun, SequentialIdentifier,
} = require("docx");
const C = require("./content");
const S = require("./solution_content");

const HERE = __dirname;
const ROOT = path.resolve(HERE, "..", "..");
const CAT = JSON.parse(fs.readFileSync(path.join(HERE, "model_catalog.json"), "utf8"));
const D = JSON.parse(fs.readFileSync(path.join(HERE, "doc_data.json"), "utf8"));

const RED = "E60000", DARK = "4A4D4E", INK = "25282B", LIGHT = "F2F2F2", MID = "BEBEBE", WHITE = "FFFFFF";
const FONT = "Arial";
const W = 9638; // A4 content width (DXA) with 2 cm margins
const pct = (v, d = 1) => (100 * Number(v)).toFixed(d) + "%";
const clean = (s) => String(s).replace(/'/g, "");

// ---------------------------------------------------------------- text helpers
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
const P = (text, opts = {}) => new Paragraph({ children: runs(text, opts.run || {}), spacing: { after: 120, line: 276 }, ...opts.para });
const PK = (text) => new Paragraph({ children: runs(text), spacing: { after: 120, line: 276 }, keepNext: true });
const H1 = (t, br = true) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: br, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const bullets = (items) => items.map((t) => new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: runs(t), spacing: { after: 80, line: 276 } }));
const numbered = (items, ref) => items.map((t) => new Paragraph({ numbering: { reference: ref, level: 0 }, children: runs(t), spacing: { after: 80, line: 276 } }));
const gap = () => new Paragraph({ children: [], spacing: { after: 120 } });
const callout = (title, text) => new Paragraph({
  shading: { fill: LIGHT, type: ShadingType.CLEAR, color: "auto" },
  border: { left: { style: BorderStyle.SINGLE, size: 24, color: RED, space: 8 } },
  spacing: { before: 120, after: 160, line: 276 }, indent: { left: 160, right: 160 },
  children: [new TextRun({ text: title + "  ", bold: true, color: RED }), ...runs(text)],
});
// Code: one paragraph, one line break per source line, leading spaces kept
function codeRuns(text, size = 15) {
  const lines = String(text).replace(/\t/g, "    ").replace(/\r/g, "").split("\n");
  return lines.map((l, i) => new TextRun({ text: l || " ", font: "Consolas", size, color: INK, break: i ? 1 : 0 }));
}
const codeBlock = (text) => new Paragraph({
  shading: { fill: LIGHT, type: ShadingType.CLEAR, color: "auto" }, spacing: { before: 60, after: 160, line: 240 },
  indent: { left: 120, right: 120 }, children: codeRuns(text, 15),
});

// ---------------------------------------------------------------- tables
const border = { style: BorderStyle.SINGLE, size: 4, color: MID };
const borders = { top: border, bottom: border, left: border, right: border };
function cell(content, w, { head = false, shade = WHITE, bold = false, code = false } = {}) {
  const children = code
    ? [new Paragraph({ children: codeRuns(content, 14), spacing: { after: 0, line: 240 } })]
    : [new Paragraph({ children: runs(String(content), { size: head ? 18 : 17, bold: head || bold, color: head ? WHITE : INK }), spacing: { after: 0 } })];
  return new TableCell({ width: { size: w, type: WidthType.DXA }, borders, children,
    shading: { fill: head ? RED : shade, type: ShadingType.CLEAR, color: "auto" }, margins: { top: 50, bottom: 50, left: 90, right: 90 } });
}
function table(headers, rows, widths, opts = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths, layout: TableLayoutType.FIXED,
    rows: [
      new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, widths[i], { head: true })) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: !opts.split, children: r.map((c, i) => cell(c, widths[i], {
        shade: ri % 2 ? LIGHT : WHITE, bold: opts.boldFirst && i === 0, code: (opts.codeCols || []).includes(i) })) })),
    ],
  });
}

// ---------------------------------------------------------------- figures with SEQ captions (List of Figures)
function pngSize(p) { const b = fs.readFileSync(p); return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) }; }
function figure(file, caption, width = 640) {
  if (!fs.existsSync(file)) return [P(`[missing image: ${path.basename(file)}]`, { run: { color: RED } })];
  const { w, h } = pngSize(file);
  const height = Math.round(width * h / w);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width, height } })] }),
    new Paragraph({ style: "Caption", alignment: AlignmentType.CENTER, spacing: { after: 200 },
      children: [new TextRun("Figure "), new SequentialIdentifier("Figure"), new TextRun(". " + caption)] }),
  ];
}
const nbImg = (n) => path.join(ROOT, "_PythonNotebook", "images", n);

// ---------------------------------------------------------------- derived data
const verdictById = Object.fromEntries(D.verdicts.map((v) => [v.id, v]));
const folders = [...new Set(CAT.measures.map((m) => m.displayFolder))].sort();
const tableRole = (t) => ({ Date: "Dimension", Time: "Dimension", Tower: "Dimension", "Incident Log": "Reference",
  "Drop Rate Threshold": "What-if parameter", "Capacity Multiplier": "What-if parameter", "Metric Selector": "Field parameter",
  _Measures: "Measures", Glossary: "Calculated (metadata)", "Tower Scorecard": "Python (1:1 Tower)", "Anomaly Log": "Python fact",
  "ETS Forecast Hourly": "Python fact", "Maintenance Windows": "Python fact", "Hypothesis Verdicts": "Python utility",
  "Detector Scorecard": "Python utility", "Forecast Model Summary": "Python utility" }[t] || "Fact");
function lineage(t) {
  const src = t.source || "";
  if (t.partitionKind === "calculated") return { origin: "DAX calculated table", param: "—", steps: src.split("\n")[0].slice(0, 80) };
  const files = [...src.matchAll(/#"([^"]+)"\s*&\s*"([^"]+)"/g)].map((m) => [m[1], m[2]]);
  const steps = [...src.matchAll(/^\s{4}(#?"[^"]+"|[A-Za-z_]\w*)\s*=/gm)].map((m) => m[1].replace(/^#?"|"$/g, ""));
  return { origin: files.length ? [...new Set(files.map((f) => f[1]))].join(", ") : "Generated in Power Query",
           param: files.length ? [...new Set(files.map((f) => f[0]))].join(", ") : "—", steps: steps.join(" > ") };
}
const backups = fs.existsSync(path.join(ROOT, "_backup")) ? fs.readdirSync(path.join(ROOT, "_backup")).sort() : [];

// ---------------------------------------------------------------- cover and front matter
const band = (text, size, bold) => new Paragraph({ shading: { fill: RED, type: ShadingType.CLEAR, color: "auto" }, spacing: { after: 0, line: 240 },
  children: [new TextRun({ text: text || " ", color: WHITE, size, bold, font: FONT })] });
const cover = [
  new Paragraph({ children: [], spacing: { before: 1800 } }),
  band("", 20), band("  " + S.docControl.title, 56, true), band("  " + S.docControl.subtitle, 30), band("", 20),
  new Paragraph({ children: [], spacing: { after: 500 } }),
  P("Power BI semantic model and leadership report, Python analytics notebooks and DAX validation: specification, findings, playbook and operations.", { run: { size: 24, color: DARK } }),
  new Paragraph({ children: [], spacing: { after: 400 } }),
  table(["Item", "Detail"], [
    ["Version", S.docControl.version], ["Date", S.docControl.date], ["Status", S.docControl.status], ["Owner", S.docControl.owner],
    ["Companion document", "Network_Reliability_Solution_Plan.docx (living plan, phase log)"],
    ["Generated", `${D.generated} from the saved TMDL, notebooks and outputs`],
  ], [2600, 7038], { boldFirst: true }),
  new Paragraph({ children: [new PageBreak()] }),
];
const phaseLog = C.phaseTracker.map((r) => {
  const row = [...r];
  return row;
});
const front = [
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun("Contents")] }),
  new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun("List of Figures")] }),
  new TableOfContents("Figures", { hyperlink: true, captionLabelIncludingNumbers: "Figure" }),
  H1("Document Control"),
  H3("Solution log by phase"),
  table(["Phase", "Name", "Status", "Notes"], phaseLog, [900, 3700, 1500, 3538]), gap(),
  H3("Version history"),
  table(["Version", "Date", "Change", "Phase"], [...C.docControl.changeLog,
    ["S1.0", "7 Nov 2026", "Solution Documentation issued (this document): executive template, TMDL-derived dictionaries, notebook outputs dictionary, report walkthrough, playbook and operations.", "Phase 6"]],
  [1000, 1500, 5938, 1200]), gap(),
  H3("Decisions"),
  table(["#", "Topic", "Decision", "Status"], C.openQuestions, [600, 1700, 5838, 1500], { boldFirst: true }),
];

// ---------------------------------------------------------------- 1 Executive Overview
const s1 = [
  H1("1. Executive Overview"),
  H2("1.1 Summary"), ...S.execSummary.map((t) => P(t)),
  H2("1.2 Business Problem"), ...bullets(C.overview.problem),
  H2("1.3 Goals and Objectives"),
  table(["Goal", "What success looks like"], C.overview.goals, [2400, 7238], { boldFirst: true }), gap(),
  ...numbered(C.overview.objectives, "numbers"),
  H2("1.4 Hypotheses and Verdicts"),
  PK("Each hypothesis was tested in the notebooks against a decision rule fixed before testing (detail in section 5)."),
  table(["ID", "Hypothesis", "Test", "Verdict"], C.overview.hypotheses.map(([id, h, t]) => [id, h, t, verdictById[id] ? verdictById[id].verdict : "—"]),
    [600, 3900, 3638, 1500], { boldFirst: true }), gap(),
  H2("1.5 Headline Findings"), ...bullets(C.findings.early),
  H2("1.6 At a Glance"),
  table(["Fact", "Value"], [
    ["Data window", C.facts.window], ["Towers", String(C.facts.towers)], ["CDR records", C.facts.records],
    ["Drop / miss / answer rate", `${C.facts.dropRate} / ${C.facts.missRate} / ${C.facts.answerRate}`],
    ["Semantic model", `${CAT.tables.length} tables, ${CAT.columns.length} columns, ${CAT.measures.length} measures in ${folders.length} display folders, ${CAT.relationships.length} relationships`],
    ["DAX validation", `${D.validation.measures_passing}/${D.validation.measures} measures, ${D.validation.cells_passed.toLocaleString("en-GB")} cells, ${D.validation.grains} grains, max difference ${Number(D.validation.max_abs_diff).toExponential(1)}`],
    ["Leadership report", `${D.pages.length} pages, ${D.pages.reduce((a, p) => a + (p.built_visuals || 0), 0)} visuals (PBIR, validated)`],
    ["Python analytics", `${D.notebooks.length} notebooks, ${D.outputs.length} output files, ${D.notebooks.reduce((a, n) => a + n.images.length, 0)} figures`],
  ], [3000, 6638], { boldFirst: true }),
];

// ---------------------------------------------------------------- 2 Literature & Methodology Review
const modelRows = D.models.map((m) => [m.model, String(m.rank), pct(m.WAPE), Number(m.MASE).toFixed(2), pct(m.coverage), pct(m.coverage_peak),
  String(m.chosen).toLowerCase() === "true" ? "Chosen" : ""]);
const detRows = D.detectors.map((d) => [d.detector, pct(d.precision), `${d.incidents_detected} / 4`, Number(d.false_flags_per_week).toFixed(1), pct(d.incident_hours_flagged)]);
const s2 = [
  H1("2. Literature and Methodology Review"),
  H2("2.1 Context"), ...C.review.context.map((t) => P(t)),
  H2("2.2 Concepts Used and Why They Matter"), table(["Concept", "Why it matters here"], C.review.practical, [2400, 7238], { boldFirst: true }), gap(),
  H2("2.3 Time Series Analysis Techniques"),
  table(["Method", "Application"], C.methodology.ts, [2600, 7038], { boldFirst: true }), gap(),
  H3("Appraisal: out-of-sample benchmark"),
  PK("Rolling-origin cross-validation, 3 folds x 6 towers x 168 hours, incident hours excluded (notebook 05). Coverage is for raw 95% intervals; the chosen model's intervals were then calibrated per daypart."),
  table(["Model", "Rank", "WAPE", "MASE", "Coverage", "Peak coverage", ""], modelRows, [2900, 700, 1100, 1000, 1300, 1600, 1038], { boldFirst: true }), gap(),
  P("ETS is the most accurate model and significantly better than every alternative (Diebold-Mariano). Prophet meets the 10% WAPE bar but loses to a weekly seasonal naïve forecast. Every model under-covers in the evening peak, which is why the production intervals are calibrated per daypart."),
  H2("2.4 Time Intelligence Methods"), table(["Method", "Application"], C.methodology.ti, [2600, 7038], { boldFirst: true }), gap(),
  H2("2.5 Statistical Methods"), ...bullets(C.methodology.stats),
  H2("2.6 Anomaly Detection Approaches"),
  PK("Six detectors and their consensus were scored against the four logged incidents (notebook 06)."),
  table(["Detector", "Precision", "Incidents caught", "False flags / week", "Incident hours flagged"], detRows, [2900, 1300, 1600, 1900, 1938], { boldFirst: true }), gap(),
  H2("2.7 Data Profile and Caveats"), ...bullets(C.review.dataFindings),
  callout("Data note.", "The data is simulated (ETL v3, 1 April to 26 May 2023). Effects and four incidents were injected on purpose so the analytics could be tested against a known ground truth. The solution runs unchanged on production telemetry; the findings would then need re-validation."),
];

// ---------------------------------------------------------------- 3 Architecture & Data Model
const lin = CAT.tables.map((t) => { const l = lineage(t); return [t.name, tableRole(t.name), l.origin, l.param, l.steps]; });
const s3 = [
  H1("3. Architecture and Data Model"),
  H2("3.1 Solution Architecture"),
  PK("Data flows from the R pipeline into a gold CSV layer, which Power Query loads into the semantic model and the notebooks read directly. The notebooks' outputs return to the model as the Python Analytics tables. The DAX validation re-computes every measure from the same files."),
  ...figure(path.join(HERE, "diagrams", "architecture.png"), "Solution architecture and data lineage."),
  H2("3.2 Semantic Model Schema"),
  PK("A star schema with three shared dimensions (Date, Time, Tower). Auto date/time is off, every path comes from a folder parameter, and all measures live in the _Measures table."),
  ...figure(path.join(HERE, "diagrams", "star_schema.png"), "Semantic model star schema, drawn from the saved TMDL."),
  table(["Table", "Role", "Cols", "Measures", "Description"], CAT.tables.map((t) => [t.name, tableRole(t.name), String(t.columnCount), String(t.measureCount), t.description]),
    [1900, 1500, 600, 900, 4738], { boldFirst: true }), gap(),
  H2("3.3 Relationships"),
  table(["From (many)", "To (one)", "Cardinality", "Filter direction", "Active"], CAT.relationships.map((r) => [clean(r.fromColumn), clean(r.toColumn),
    r.fromCardinality === "one" ? "One-to-one" : "Many-to-one", r.crossFilteringBehavior === "bothDirections" ? "Both" : "Single", r.isActive === false || r.isActive === "false" ? "No" : "Yes"]),
  [3000, 2200, 1500, 1638, 1300]), gap(),
  callout("Design note.", "Tower to Tower Scorecard is one-to-one and filters both ways, so a Risk Tier slicer behaves like a Tower filter. REMOVEFILTERS('Tower') therefore also clears Tower Scorecard filters; the validation engine mirrors this."),
  H2("3.4 Power Query Lineage"),
  PK("Source file, folder parameter and applied steps for every table, read from the partition definitions in TMDL. Full source code is in Appendix D."),
  table(["Table", "Role", "Source", "Parameter", "Applied steps"], lin, [1700, 1300, 2000, 1300, 3338], { boldFirst: true }), gap(),
  H2("3.5 Parameters"),
  table(["Parameter", "Value", "Purpose"], CAT.expressions.map((e) => [e.name, e.value, e.description]), [2000, 4000, 3638], { boldFirst: true }), gap(),
  H2("3.6 Measure Organisation"),
  PK(`${CAT.measures.length} measures in numbered display folders. Legacy and reference logic is kept in labelled subfolders so earlier numbers stay reproducible. Full DAX is in Appendix A.`),
  table(["Display folder", "Measures", "Hidden"], folders.map((f) => { const ms = CAT.measures.filter((m) => m.displayFolder === f); return [f, String(ms.length), String(ms.filter((m) => m.isHidden).length)]; }),
    [5638, 2000, 2000]), gap(),
  H2("3.7 Validation"),
  P(`Every measure was re-computed in Python (dax_engine.py) from the gold files with Power Query rules and DAX semantics, and compared cell by cell with values exported from Power BI. Latest run: ${D.validation.measures_passing} of ${D.validation.measures} measures and ${D.validation.cells_passed.toLocaleString("en-GB")} of ${D.validation.cells_tested.toLocaleString("en-GB")} cells match across ${D.validation.grains} grains at ${D.validation.tolerance} (largest difference ${Number(D.validation.max_abs_diff).toExponential(1)}); DAX logic bugs found: ${D.validation.dax_logic_bugs}.`),
];

// ---------------------------------------------------------------- 4 Report Walkthrough
const kindName = { lineChart: "Line chart", columnChart: "Column chart", barChart: "Bar chart", clusteredBarChart: "Clustered bar chart",
  tableEx: "Table", pivotTable: "Heatmap matrix", scatterChart: "Scatter", azureMap: "Map", cardVisual: "Narrative card", multiRowCard: "Narrative card" };
const s4 = [
  H1("4. Report Walkthrough"),
  H2("4.1 How the Report Works"), ...bullets(S.reportStandards),
  P("Navigation uses the page tabs. Month and Tower slicers are synced across pages. Any tower can be opened in Tower Detail by drill-through, and every visual title is the question it answers."),
];
D.pages.forEach((p, i) => {
  s4.push(H2(`4.${i + 2} ${p.name}`));
  s4.push(...figure(path.join(HERE, "report_images", p.name + ".png"), `${p.name} page (Power BI Desktop, all towers, full period).`));
  if (p.headline) s4.push(callout("Headline.", p.headline));
  s4.push(P(S.pageNotes[p.name] || ""));
  if (p.kpis.length) s4.push(P("**KPI strip:** " + p.kpis.join(", ") + "."));
  if (p.slicers.length) s4.push(P("**Slicers:** " + p.slicers.map((s) => s.replace(/.*\[|\]/g, "")).join(", ") + "."));
  if (p.visuals.length) s4.push(table(["Question answered", "Visual"], p.visuals.map((v) => [v.question, kindName[v.kind] || v.kind]), [7238, 2400]), gap());
});

// ---------------------------------------------------------------- 5 Python Analytics & Hypotheses
const s5 = [
  H1("5. Python Analytics and Hypotheses"),
  H2("5.1 Notebooks"),
  PK("Each notebook follows the same structure: Introduction and Hypotheses, Review, Methodology, Analysis, Conclusion, Recommendations. All eight ran end to end with no errors on the final data."),
  table(["Notebook", "Content", "Figures"], C.notebooks.map(([n, c]) => [n, c, String((D.notebooks.find((x) => x.id === n) || { images: [] }).images.length)]), [2800, 5838, 1000], { boldFirst: true }), gap(),
  H2("5.2 Hypothesis Verdicts"),
  PK("Verdicts are written by the notebooks to outputs/hypothesis_verdicts.csv and loaded into the model; the evidence is quoted from each notebook's key-results cell."),
  table(["ID", "Verdict", "Evidence", "Caveat"], D.verdicts.map((v) => [v.id, v.verdict, v.evidence, v.caveat]), [600, 1300, 4738, 3000], { boldFirst: true, split: true }), gap(),
];
D.notebooks.forEach((n, i) => {
  const meta = C.notebooks.find(([id]) => id === n.id);
  s5.push(H2(`5.${i + 3} ${n.title.replace(/^\d+\s*[—-]\s*/, "")}`));
  if (meta) s5.push(P(`**${n.id}** — ${meta[1]}.`));
  s5.push(H3("Findings"), ...bullets(n.conclusion));
  n.images.forEach((img) => s5.push(...figure(nbImg(img), (S.figureCaptions[img] || img) + ` (notebook ${img.slice(0, 2)})`, 600)));
});
s5.push(H2(`5.${D.notebooks.length + 3} Data Caveats`), ...bullets([
  "The data is simulated; effect sizes reflect the simulation design and must be re-estimated on production data.",
  "Eight weeks of history support daily and weekly seasonality but not monthly or annual patterns.",
  "Capacity is an assumption (1.25 x the clean p99 baseline), not engineering data.",
  "CDR and PCMD feeds share no call identifier, so signalling effects are measured at tower-hour level, not per call.",
  "Detector precision is scored against four logged incidents; more real incidents are needed to tune thresholds.",
]));

// ---------------------------------------------------------------- 6 Strategic Recommendations & Playbook
const s6 = [
  H1("6. Strategic Recommendations and Playbook"),
  H2("6.1 Strategic Summary"), P(C.findings.conclusion),
  H2("6.2 Tower Playbook"),
  PK("From outputs/tower_scorecard.csv (notebook 08). Risk score 0-100 combines the load-adjusted reliability gap (30%), drop-rate trend (20%), anomaly rate (20%), capacity utilisation (20%) and signalling time (10%)."),
  table(["Tower", "Risk", "Reliability gap", "Capacity (upper bound)", "Recommended actions", "Next maintenance"], D.towers.map((t) => [
    t.Tower, `${Math.round(t.risk_score)} ${t.risk_tier}`, (t.reliability_gap >= 0 ? "+" : "") + pct(t.reliability_gap, 0), `${pct(t.util_p99_based)} — ${String(t.status).split(" (")[0]}`,
    t.recommended_actions, String(t.next_maintenance_start).slice(0, 16)]), [1300, 1000, 1100, 1500, 3400, 1338], { boldFirst: true }), gap(),
  H2("6.3 Action Plan"),
  table(["Horizon", "Action", "Owner", "Track with"], S.actionPlan, [1200, 4300, 1700, 2438]), gap(),
  H2("6.4 Alert Routing"),
  table(["Detector", "What it catches", "Route to", "Typical lead time"], S.alertRouting, [2600, 3200, 2200, 1638], { boldFirst: true }), gap(),
  H2("6.5 Recommendations by Notebook"),
  PK("Quoted from each notebook's Recommendations section."),
];
D.notebooks.forEach((n) => { if (n.recommendations.length) s6.push(H3(n.id), ...bullets(n.recommendations)); });

// ---------------------------------------------------------------- 7 Operations & Maintenance
const s7 = [
  H1("7. Operations and Maintenance"),
  H2("7.1 Refresh Cadence"), table(["Task", "How", "When"], S.refresh, [2300, 5038, 2300], { boldFirst: true }), gap(),
  H2("7.2 TMDL and Report Change Management"), ...bullets(S.changeManagement),
  H2("7.3 Notebook Execution Protocol"), ...bullets(S.notebookProtocol),
  H2("7.4 Measure Re-validation"),
  ...numbered([
    "Save the model in Power BI Desktop and keep it open.",
    "Update the matching function in `_daxValidation/dax_engine.py` for any changed measure.",
    "Run `.venv/Scripts/python _daxValidation/build_queries.py` (writes queries.dax for 20 grains).",
    "Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File _daxValidation/export_reference.ps1` (needs DAX Studio's ADOMD client).",
    "Execute `00_dax_validation.ipynb` with `python -m nbconvert`; release only at 100% pass.",
  ], "steps"),
  H2("7.5 Backups"),
  PK("Backups taken before each change, in _backup\\:"),
  ...bullets(backups.length ? backups : ["(none found)"]),
  H2("7.6 Lessons Learned"), ...bullets(S.lessons),
];

// ---------------------------------------------------------------- Appendices
const appA = [H1("Appendix A. Measure Dictionary"),
  P(`All ${CAT.measures.length} measures, read from the saved TMDL (${clean(CAT.source)}). Grouped by display folder; DAX is shown exactly as stored.`)];
folders.forEach((f, i) => {
  const ms = CAT.measures.filter((m) => m.displayFolder === f);
  appA.push(H2(`A.${i + 1} ${f}`));
  appA.push(table(["Measure", "Description and format", "DAX"], ms.map((m) => [
    m.name + (m.isHidden ? " (hidden)" : ""), `${m.description}\nFormat: ${m.formatString || "Text"}`.replace("\n", " — "), m.expression]),
  [2000, 3000, 4638], { boldFirst: true, codeCols: [2], split: true }), gap());
});
const appB = [H1("Appendix B. Column Dictionary"), P(`All ${CAT.columns.length} columns in ${CAT.tables.length} tables, read from the saved TMDL. Calculated columns show their DAX.`)];
CAT.tables.forEach((t, i) => {
  const cols = CAT.columns.filter((c) => c.table === t.name);
  if (!cols.length) return;
  appB.push(H2(`B.${i + 1} ${t.name}`));
  if (t.description) appB.push(P(t.description, { run: { italics: true, color: DARK } }));
  appB.push(table(["Column", "Type", "Format / sort by", "Description"], cols.map((c) => [
    c.name + (c.isHidden ? " (hidden)" : "") + (c.calculated ? " (calculated)" : ""), c.dataType || "—",
    [c.formatString, c.sortByColumn ? "sort by " + c.sortByColumn : ""].filter(Boolean).join("; ") || "—",
    c.description + (c.calculated && c.expression ? `  DAX: ${c.expression}` : "")]), [2300, 1000, 1700, 4638], { boldFirst: true, split: true }), gap());
});
const appC = [H1("Appendix C. Relationships"), P("As stored in relationships.tmdl."),
  table(["Name", "From", "To", "Cardinality", "Filter"], CAT.relationships.map((r) => [String(r.name).slice(0, 8) + "…", clean(r.fromColumn), clean(r.toColumn),
    r.fromCardinality === "one" ? "1:1" : "*:1", r.crossFilteringBehavior === "bothDirections" ? "Both" : "Single"]), [1100, 3300, 2500, 1300, 1438])];
const appD = [H1("Appendix D. Table Sources (Power Query and DAX)"), P("Partition source for every table, as stored in TMDL. Paths come from the Gold Folder and Python Outputs Folder parameters.")];
CAT.tables.forEach((t) => { appD.push(H3(`${t.name} — ${t.partitionKind === "m" ? "Power Query (M)" : "DAX"}, ${t.partitionMode}`), codeBlock(t.source || "(none)")); });
const appE = [H1("Appendix E. Python Output Dictionary"),
  P("Every file in _PythonNotebook\\outputs. Column descriptions come from the model where the file is loaded into Power BI, otherwise from outputs_dictionary.json. The parquet layer is documented in _PythonNotebook\\data\\data_dictionary.md.")];
D.outputs.forEach((o, i) => {
  appE.push(H2(`E.${i + 1} ${o.file}`));
  appE.push(P(`**Notebook:** ${o.notebook}.  **Rows:** ${o.rows.toLocaleString("en-GB")}.  **Power BI table:** ${o.model_table}.`));
  if (o.purpose) appE.push(P(o.purpose));
  appE.push(table(["Column", "Type", "Description"], o.columns.map((c) => [c.name, c.dtype, c.description]), [2600, 1100, 5938], { boldFirst: true, split: true }), gap());
});
const appF = [H1("Appendix F. File Manifest"), P(`Generated ${D.generated} by scanning the project folders.`),
  table(["Folder", "Files", "Size (MB)", "Purpose", "Files listed"], D.manifest.map((m) => [m.folder, String(m.files), m.size_mb.toFixed(2), m.purpose,
    m.names.length ? m.names.join(", ") : "(many — see folder)"]), [2300, 700, 900, 2400, 3338], { boldFirst: true, split: true })];
const appG = [H1("Appendix G. Glossary of Terms"), P("Technical terms used in this document. Every report measure is defined in Appendix A and on the report's Glossary page."),
  table(["Term", "Meaning"], S.glossary, [2600, 7038], { boldFirst: true })];

// ---------------------------------------------------------------- document
const doc = new Document({
  creator: S.docControl.owner, title: `${S.docControl.title} — ${S.docControl.subtitle}`,
  styles: {
    default: { document: { run: { font: FONT, size: 21, color: INK } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 40, bold: true, color: RED }, paragraph: { spacing: { before: 0, after: 240 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 36, bold: true, color: RED }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true, outlineLevel: 0, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: RED, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 26, bold: true, color: DARK }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 22, bold: true, color: RED }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
      { id: "Caption", name: "Caption", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 17, italics: true, color: DARK }, paragraph: { spacing: { before: 0, after: 200 } } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "■", alignment: AlignmentType.LEFT, style: { run: { color: RED, size: 14 }, paragraph: { indent: { left: 400, hanging: 280 } } } }] },
    { reference: "numbers", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { run: { color: RED, bold: true }, paragraph: { indent: { left: 400, hanging: 320 } } } }] },
    { reference: "steps", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { run: { color: RED, bold: true }, paragraph: { indent: { left: 400, hanging: 320 } } } }] },
  ] },
  features: { updateFields: true },
  sections: [
    { properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } }, children: cover },
    {
      properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1300, bottom: 1134, left: 1134, right: 1134 } } },
      headers: { default: new Header({ children: [new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: RED, space: 4 } }, children: [
        new TextRun({ text: S.docControl.title, bold: true, color: RED, size: 16 }),
        new TextRun({ text: `   |   ${S.docControl.subtitle} v${S.docControl.version}   |   ${S.docControl.status}`, color: DARK, size: 16 })] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
        new TextRun({ text: "Page ", color: DARK, size: 16 }), new TextRun({ children: [PageNumber.CURRENT], color: DARK, size: 16 }),
        new TextRun({ text: " of ", color: DARK, size: 16 }), new TextRun({ children: [PageNumber.TOTAL_PAGES], color: DARK, size: 16 })] })] }) },
      children: [...front, ...s1, ...s2, ...s3, ...s4, ...s5, ...s6, ...s7, ...appA, ...appB, ...appC, ...appD, ...appE, ...appF, ...appG],
    },
  ],
});
const out = path.resolve(HERE, "..", "Network_Reliability_Solution_Documentation.docx");
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(out, buf); console.log("Wrote", out); });
