// Authored narrative for the Solution Documentation (Phase 6).
// Numbers quoted here were checked against the executed notebooks and outputs on 7 Nov 2026;
// tables, dictionaries and verdicts in the document are generated from files, not from this text.
module.exports = {
  docControl: {
    title: "Network Reliability Analysis",
    subtitle: "Solution Documentation",
    version: "1.0",
    date: "7 November 2026",
    status: "Final — Phase 6 approved",
    owner: "Network Analytics",
  },

  execSummary: [
    "This solution gives network leadership one governed view of call reliability across six California towers. It combines a Power BI semantic model and a 10-page leadership report with eight Python notebooks that test the drivers of reliability, benchmark forecasts and score anomaly detectors. Every report measure is defined once in the model and was re-computed independently in Python to a tolerance of 1e-9.",
    "The main finding is that reliability is driven first by load and second by tower-specific weakness. Drops rise steeply with traffic at every tower, and Oakland and Los Angeles carry about 1.9 times San Diego's odds of a drop at the same load, which points to coverage or equipment rather than congestion. Signalling latency moves with call failures and gives early warning.",
    "Demand is predictable. ETS forecasts tower load within 6.9% WAPE, ahead of Prophet and the simple benchmarks, and calibrated intervals are now trustworthy in the evening peak. The previous anomaly alert was mostly noise; the new consensus detector catches all four logged incidents with eight times the precision and about a third of the false alarms.",
  ],

  // As-built report standards (section 4.1)
  reportStandards: [
    "Every page has a brand-red title band with an insight headline and the data-coverage line, a strip of six KPI cards, and four to five core visuals.",
    "Slicers sit in the title band: Month and Tower are synced across pages; pages add their own (date range, drop-rate threshold, capacity multiplier, risk tier, severity, glossary folder).",
    "Every visual title is the question it answers; subtitles name the measures shown.",
    "Single-axis charts only. Brand red marks the focus series and alerts, greys give context, and towers use a fixed colour-blind-safe palette assigned alphabetically, so a tower keeps its colour on every page.",
    "Anomaly severity uses status colours (High red, Medium amber, Low grey) and is always labelled, never colour alone.",
    "Readable sizes on a 1920 x 1080 page: visual titles 16pt, KPI values 32pt, KPI labels 14pt, tables and narrative 13pt, axes and legends 12-13pt; heatmap cells in thousands.",
    "Known limits: KPI cards show the value only (the planned comparison line under each value did not render); the map's background tiles depend on the tenant's Azure Maps setting; Tower Detail shows \"--\" until opened by drill-through.",
  ],

  // Board reading notes for each report page (section 4)
  pageNotes: {
    "Executive Overview": "Start here. The headline and KPI strip say whether the network is healthy; the trend shows whether the drop rate is moving against its 7-day average; the tower ranking and scorecard say where to act and what to do. Read the scorecard's Recommended Actions as the agenda for the operations review.",
    "Reliability & Call Quality": "Use the p-chart to separate real change from daily noise: only points outside the control limits deserve a response. The hourly view shows the load effect (drops rise in busy hours); the call-versus-text view shows that voice calls fail more often. The interval table says which tower differences are statistically real.",
    "Traffic & Time Intelligence": "The heatmap shows when the network is busiest (weekday evenings, peaking at 18:00). Use the same-day-last-week line to judge growth without weekday effects, and the weekend view to plan staffing per tower type: business towers empty at weekends while leisure towers fill up.",
    "Towers & Geography": "Locate the problem. Bubble size is traffic and colour is drop rate. The scatter answers whether busier towers are less reliable; the ranking table adds the load-adjusted reliability gap, which is the fair way to compare towers of different size.",
    "Forecast & Capacity": "Next week's demand is shown as a range, never a single number. Capacity utilisation uses the calibrated upper bound against an assumed capacity (1.25 x the clean busy-hour baseline); treat it as an early warning until engineering capacity figures replace the assumption. The model table explains why ETS was chosen.",
    "Anomaly Detection & Alerts": "The consensus detector flags tower-hours where at least two independent detectors agree (or CUSUM drift alarms). High severity means three or more detectors agree. The detector chart shows how trustworthy each signal is; the table lists the hours to investigate and which detectors fired.",
    "Signalling (PCMD)": "Signalling time is the control-plane view. A spike here with normal traffic (as at San Jose on 24-25 April) is a core-network problem, not congestion. Each +100 ms of average procedure time multiplies the odds of a drop by about 1.5.",
    "Statistical Insights": "The evidence page: the verdict for each hypothesis, the forecast benchmark and the detector scorecard. These numbers are fixed results from the notebooks and do not change with slicers.",
    "Tower Detail": "Drill-through page: right-click any tower and choose Drill through > Tower Detail. It brings together the tower's actions, drop-rate drift against the network, next week's demand range and its alert hours.",
    "Glossary": "Every visible measure with its definition and format, read directly from the model's metadata, so the glossary can never fall out of step with the report.",
  },

  // Figure captions for notebook images (section 5)
  figureCaptions: {
    "01_daily_network_records.png": "Daily network records with the four injected incidents marked.",
    "02_daily_p_charts_by_tower.png": "Daily drop-rate Laney p'-charts by tower; points outside the limits are special-cause days.",
    "02_drop_rate_by_tower_ci.png": "Drop rate by tower with 95% Wilson intervals.",
    "02_weekend_volume_effect_by_tower.png": "Weekend versus weekday volume by tower: business and leisure towers move in opposite directions.",
    "03_drop_rate_by_load_decile.png": "Drop rate by load decile at every tower: the congestion effect.",
    "03_glm_odds_ratios.png": "Binomial GLM: tower odds of a drop at the same load, relative to San Diego.",
    "04_acf_pacf_los_angeles.png": "Autocorrelation and partial autocorrelation, Los Angeles hourly load.",
    "04_hour_of_day_index.png": "Hour-of-day index: load relative to the average hour.",
    "04_mstl_los_angeles.png": "MSTL decomposition of Los Angeles hourly load (trend, daily, weekly, remainder).",
    "04_weekday_hour_heatmap.png": "Average load by weekday and hour.",
    "05_benchmark_wape_coverage.png": "Out-of-sample forecast benchmark: WAPE and interval coverage by model.",
    "05_final_forecast_by_tower.png": "Final ETS forecast for the next 7 days with calibrated 95% intervals.",
    "06_current_flags_by_hour.png": "Current forecast-interval flags by hour of day (outside incidents).",
    "06_detector_incident_matrix.png": "Which detector catches which incident, and how fast.",
    "06_incident_timelines.png": "Incident timelines with the natural detector signal for each incident.",
    "07_failure_rate_by_signalling_decile.png": "Call failure rate by signalling-duration decile.",
    "07_san_jose_signalling_slowdown.png": "San Jose signalling slowdown (24-25 April) against normal traffic.",
    "08_capacity_utilisation_outlook.png": "Next-week busy-hour utilisation of assumed capacity by tower.",
    "08_tower_risk_score.png": "Tower risk score and its components.",
  },

  // Section 6 playbook
  actionPlan: [
    ["0-30 days", "Switch alerting to the consensus detector and route alerts by detector type", "NOC lead", "Anomaly Precision %, false flags per week (Detector Scorecard)"],
    ["0-30 days", "Field engineering review at Oakland and Los Angeles (load-adjusted reliability gap +27% and +23%)", "Radio engineering", "Load-Adjusted Reliability Gap, Drop Rate vs Network (bps)"],
    ["0-30 days", "Investigate Sacramento's drop-rate rise flagged by CUSUM", "Radio optimisation", "Drop Rate Rolling 7D, CUSUM alarms in the Anomaly Log"],
    ["0-30 days", "Book maintenance in each tower's recommended overnight window", "Field operations", "Next Maintenance Window"],
    ["30-90 days", "Replace the assumed capacity (1.25 x clean p99) with engineering capacity per tower", "Capacity planning", "Capacity Utilisation %, Towers on Capacity Watch"],
    ["30-90 days", "Plan capacity relief for towers on Watch (upper bound >= 90%): Los Angeles, San Diego, Sacramento", "Capacity planning", "Capacity Utilisation %"],
    ["30-90 days", "Add a shared call identifier between CDR and PCMD feeds", "Data engineering", "Enables call-level signalling analysis"],
    ["Ongoing", "Weekly risk-tier review; monthly forecast benchmark and detector re-baseline", "Network analytics", "Tower Risk Score, Model WAPE"],
  ],
  alertRouting: [
    ["Volume remainder / Isolation Forest", "Sudden traffic loss or surge (outage, flash crowd)", "Field operations and capacity", "First hour"],
    ["Signalling z", "Control-plane slowdown with normal traffic", "Core-network team", "First hour"],
    ["Drop-rate z / CUSUM drift", "Gradual radio degradation", "Radio optimisation", "Within 1-2 days"],
    ["Forecast interval (legacy)", "Kept for reference only; not used for alerting", "—", "—"],
  ],

  // Section 7 operations
  refresh: [
    ["Check consistency", "`.venv/Scripts/python health_check.py` (read-only, 16 checks: model, validation, report, notebooks, outputs, documents, git hygiene)", "Before and after any change"],
    ["Refresh network data", "Run telco_etl_offline.R (writes data\\gold), then Refresh in Power BI Desktop and save", "On each data load"],
    ["Refresh the reference forecast", "Run 02_Forecasting_with_Prophet.qmd (or its purl'd R code) to rewrite cdr_hour_forecast.csv", "With each data load"],
    ["Refresh Python analytics", "`.venv/Scripts/python _PythonNotebook/run_notebooks.py` (all, in order), then Refresh the seven Python Analytics tables and save", "Weekly (risk tiers); monthly (benchmark, detector thresholds)"],
    ["Re-validate measures", "`build_queries.py` → `export_reference.ps1` → run `00_dax_validation.ipynb`; expect 100% pass at 1e-9", "After any measure or data-shape change"],
    ["Regenerate the report", "Edit `_brief/report-spec.md`, run `_staging/build_report.py`, validate, install pages, reload Desktop", "On report changes"],
    ["Rebuild documentation", "Run `extract_tmdl.py`, `make_diagrams.py`, `prepare_doc_data.py`, `node build_solution.js`, then `finalise_docs.ps1`", "After any model, report or notebook change"],
  ],
  changeManagement: [
    "Back up first: copy the model or report folder to `_backup\\<area>_before_<change>_<date>` before any change.",
    "Live edits (Desktop open): change the model in Desktop or through the modeling tools, then save at once and confirm the TMDL on disk changed.",
    "Offline edits (TMDL or PBIR files): close Desktop first; otherwise Desktop overwrites the files on its next save.",
    "Model logic changes (measure DAX, relationships, sources) need approval and a re-validation run before release; descriptions and formatting do not.",
    "Sort keys belong in Power Query, never in calculated columns that reference the column they sort.",
    "Keep the folder parameters (`Gold Folder`, `Python Outputs Folder`) as the only place paths are set.",
  ],
  notebookProtocol: [
    "Use the project environment: `.venv` (Python 3.12) and the `telco-reliability` kernel. Run with `run_notebooks.py` or `python -m nbconvert`, never the global `jupyter` launcher.",
    "Edit the sources in `notebooks_src\\*.py` (jupytext percent format); `run_notebooks.py` rebuilds and executes the `.ipynb` files in order (08 needs 05 and 06).",
    "Each notebook ends with a key-results cell; conclusions quote only those values. After a re-run, check the conclusions still match the key results.",
    "Prophet uses sampling, so its coverage figures vary by a few tenths of a point between runs; ETS and every other model are deterministic (seed 42).",
    "Clean logged incidents from history before refitting forecasts, and give forecasts as ranges.",
  ],
  lessons: [
    "Save after live edits and confirm the TMDL on disk.",
    "Close Desktop before offline TMDL or PBIR edits.",
    "A 1:1 two-way relationship puts both tables in each other's filter context: REMOVEFILTERS('Tower') also clears Tower Scorecard filters.",
    "On a marked date table, a filter on Date[Date] replaces every other Date filter (DATEADD, DATESINPERIOD and similar).",
    "Report visuals: Power BI shrinks chart labels to fit unless responsive sizing is turned off; set font sizes on each chart.",
    "Never present a forecast as a single number; use the calibrated range.",
    "Base capacity on a clean high percentile, not the maximum hour, which may be an incident.",
  ],

  // Appendix glossary of terms (measures are in Appendix A and the report Glossary page)
  glossary: [
    ["bps (basis points)", "Hundredths of a percentage point; +85 bps = 0.85 percentage points above the network."],
    ["CDR", "Call detail record: one record per call or text event, with outcome (answered, dropped, missed)."],
    ["Clean p99 baseline", "The 99th-percentile hourly load excluding incident hours; the basis for assumed capacity."],
    ["Conformal calibration", "Scaling forecast intervals per daypart so held-out coverage matches the 95% target."],
    ["Consensus detector", "Flags a tower-hour when at least two of five detectors agree, or CUSUM drift alarms."],
    ["CUSUM", "Cumulative-sum control chart that detects small, persistent shifts (gradual degradation)."],
    ["Diebold-Mariano test", "Tests whether one forecast is significantly more accurate than another."],
    ["Drill-through", "Right-click navigation from any tower to the Tower Detail page, filtered to that tower."],
    ["ETS", "Exponential smoothing with trend and seasonality; the production forecast model."],
    ["Isolation Forest", "Machine-learning anomaly detector that isolates unusual combinations of features."],
    ["Laney p'-chart", "Control chart for proportions that allows for extra-binomial variation between days."],
    ["MASE", "Mean absolute scaled error: forecast error relative to a seasonal naïve forecast."],
    ["MSTL", "Decomposition of a series into trend, multiple seasonal components and remainder."],
    ["PBIP / PBIR / TMDL", "Power BI project format; its report definition (JSON) and model definition (text) files."],
    ["PCMD", "Per-call measurement data: signalling procedures and their durations."],
    ["Tower-hour", "One tower in one clock hour; the grain of the anomaly log."],
    ["WAPE", "Weighted absolute percentage error: total absolute error divided by total actual load."],
    ["Wilson interval", "Confidence interval for a proportion that stays reliable for small counts."],
  ],
};
