// Content for the living Solution Plan document.
// Edit this file as phases progress, then run: node build_plan.js

const facts = {
  window: "1 Apr 2023 00:00 – 26 May 2023 23:59 (8 weeks, 56 days, 1,344 hours)",
  towers: 6,
  records: "1,384,919",
  dropped: "50,654",
  answered: "1,287,146",
  missed: "47,119",
  calls: "843,876",
  texts: "541,043",
  dropRate: "3.66%",
  missRate: "3.40%",
  answerRate: "92.94%",
  forecastHorizon: "27 May – 2 Jun 2023 (168 hours per tower, 1,008 rows)",
  anomalies: "332 of 8,064 tower-hours (4.1%) outside the 95% interval; 178 above, 154 below; in-sample WAPE 9.8%",
};

const docControl = {
  title: "Network Reliability Analytics",
  subtitle: "Solution Plan, Review & Implementation Roadmap",
  version: "1.0",
  date: "7 November 2026",
  status: "Final — handover accepted 7 Nov 2026",
  owner: "Ishmael (Solution Owner)",
  changeLog: [
    ["0.1", "7 Nov 2026", "Initial plan: asset audit, pillars, techniques catalogue, roadmap, technical specification, open questions.", "Phase 0"],
    ["0.2", "7 Nov 2026", "Plan approved by the Solution Owner. Open questions resolved (section 7.1). Re-simulation of the data added as the first step of Phase 1.", "Phase 0 → 1"],
    ["0.3", "7 Nov 2026", "Step 1.0 complete: data re-simulated over 8 weeks with tower differences, load-driven drops and four incidents (ETL v3); two new gold extracts and an incident log added; Prophet forecast re-fitted; Power BI refreshed and reconciled. Sections 2.3, 2.4, 3.2, 5.2, 6.2 and 6.8 updated.", "Phase 1"],
    ["0.4", "7 Nov 2026", "Phase 1 complete: star schema (Date, Time, Tower + 7 fact/reference tables), 18 relationships, auto date/time off, what-if and field parameters, 109 documented measures in 11 folders, all tested across date, hour, tower and service-type grains and saved to TMDL. Sections 6.2 and 6.3 now generated from the saved TMDL.", "Phase 1"],
    ["0.5", "7 Nov 2026", "Phase 1 signed off. Phase 2 complete: 109 of 109 measures reproduced in Python across 15 grains (74,120 cells) at 1e-9 tolerance; no DAX logic bugs; three engine behaviours mirrored. New section 6.9.", "Phase 2"],
    ["0.6", "7 Nov 2026", "Phase 2 signed off. Phase 3 complete: eight analytics notebooks executed end to end with zero errors; all eight hypotheses given verdicts; forecast benchmark, anomaly detector set, risk scoring, capacity outlook and maintenance windows exported for Phase 4. Section 5 rewritten from verified results; new section 6.10.", "Phase 3"],
    ["0.7", "7 Nov 2026", "Phase 3 signed off. Phase 4 complete: seven Python Analytics tables loaded through Power Query (sort keys in Power Query), 1:1 two-way Tower Scorecard relationship, folder 10 Python Analytics; forecast measures moved to calibrated ETS, capacity to the clean p99 baseline, anomaly measures to the consensus detector (legacy logic kept as labelled measures). 146 measures re-validated in Python over 20 grains (102,492 cells, 100% pass). Statistical Insights page moved to Phase 5.", "Phase 4"],
    ["0.8", "7 Nov 2026", "Phase 4 signed off. Phase 5 complete: 10-page leadership report generated from the approved spec by _staging\build_report.py (138 visuals), CorporateRed theme, blank page removed, original report backed up to _backup\report_before_phase5. PBIR validation 0 errors / 0 warnings; every page rendered in Power BI Desktop and reviewed from screenshots over three fix rounds.", "Phase 5"],
    ["0.9", "7 Nov 2026", "Phase 5 signed off (after a readability pass that raised report text sizes). Phase 6 complete: master Solution Documentation (.docx and .pdf) generated from the saved TMDL, notebooks and outputs, with measure, column, Power Query and Python output dictionaries, architecture and schema diagrams, report walkthrough, playbook and operations guide. Notebooks re-run with the final tower colours (8/8 clean); model refreshed; 146/146 measures re-validated (102,492 cells).", "Phase 6"],
    ["1.0", "7 Nov 2026", "Phase 6 signed off. Phase 7 complete: handover runbook (README.md: setup, routine tasks, change rules, known limits and open items) and health_check.py, a read-only 16-point check that the model, validation, report, notebooks, outputs and documents agree (14 pass, 2 known warnings, 0 fail at handover). Handover accepted by the owner on 7 Nov 2026.", "Phase 7"],
  ],
};

const phaseTracker = [
  ["0", "Discovery & Implementation Plan", "Approved", "Signed off 7 Nov 2026 (v0.2)"],
  ["1", "Model Foundations (Semantic Model & DAX)", "Approved", "Signed off 7 Nov 2026 (v0.4)"],
  ["2", "DAX Validation in Python", "Approved", "Signed off 7 Nov 2026 (v0.5)"],
  ["3", "Python Analytics Notebooks", "Approved", "Signed off 7 Nov 2026 (v0.6)"],
  ["4", "Integrate Python Analytics into Power BI", "Approved", "Signed off 7 Nov 2026 (v0.7)"],
  ["5", "Leadership Report (PBIR)", "Approved", "Signed off 7 Nov 2026 (v0.8)"],
  ["6", "End-to-End Documentation", "Approved", "Signed off 7 Nov 2026 (v0.9)"],
  ["7", "Handover & Maintenance", "Accepted", "Handover accepted 7 Nov 2026 (v1.0)"],
];

// ---------------- Section 1 ----------------
const overview = {
  intro: [
    "This document sets out the plan for a network reliability analytics solution built in two connected parts: a governed Power BI semantic model and leadership report, and a set of reproducible Python notebooks that validate every report metric and add statistical, forecasting and anomaly-detection depth. Python results flow back into Power BI so leaders can slice them alongside operational KPIs.",
    "The solution builds on existing assets: a Bronze → Silver → Gold telemetry pipeline (Call Detail Records and Per-Call Measurement Data), an hourly Prophet forecast with anomaly bounds, an R Shiny prototype, and a Power BI project with the Gold tables already loaded.",
  ],
  problem: [
    "Dropped and missed calls are the most visible failure a subscriber experiences. They drive complaints, churn and regulatory exposure.",
    "Network operations teams react to faults after customers notice them. There is no single, trusted view that links traffic load, call outcomes, expected demand and out-of-pattern behaviour at tower level.",
    "Capacity and maintenance decisions are made without a quantified forecast range, so towers are either over-provisioned or saturate at peak.",
  ],
  goals: [
    ["Trusted KPIs", "One governed measure layer for volume, reliability, time intelligence, forecast and anomaly metrics, each proven against raw data in Python."],
    ["Early warning", "Detect towers behaving outside their expected range within the hour, and separate congestion (above range) from fault-type behaviour (below range)."],
    ["Demand planning", "Forecast tower load by hour and day with honest uncertainty ranges to support capacity and maintenance scheduling."],
    ["Board-level insight", "A concise leadership report that explains what is happening, why, and what to do next."],
  ],
  objectives: [
    "Build a star-schema semantic model with a `_Measures` table of ~95 documented measures in numbered display folders.",
    "Validate 100% of measures in Python with zero variance (tolerance 1e-9).",
    "Deliver eight analytics notebooks covering descriptive statistics, hypothesis testing, time-series decomposition, forecasting with benchmarks, anomaly detection, signalling analysis and prescriptive capacity planning.",
    "Integrate Python outputs (tower risk scores, anomaly log, benchmarked forecasts) back into Power BI.",
    "Publish a 10-page leadership report and a complete solution document (.docx and .pdf).",
  ],
  hypotheses: [
    ["H1", "Traffic follows a strong intraday cycle, with a sustained business-hours peak.", "Profile by hour; seasonal strength from STL; Kruskal-Wallis across hours."],
    ["H2", "Drop rate rises with traffic load (congestion effect).", "Binomial GLM / logistic regression of drops on load; chi-square of drop rate by peak vs off-peak."],
    ["H3", "Drop rate differs materially between towers.", "Chi-square test of homogeneity; Wilson confidence intervals; p-chart by tower."],
    ["H4", "Weekends behave differently from weekdays in volume and reliability.", "Mann-Whitney U / two-proportion z-test on weekday vs weekend."],
    ["H5", "An hourly Prophet model forecasts tower load within 10% WAPE with ~95% interval coverage.", "Rolling-origin cross-validation; WAPE, MASE, coverage."],
    ["H6", "Prophet beats simple benchmarks (seasonal naïve, ETS, SARIMA).", "Same back-test; Diebold-Mariano test on errors."],
    ["H7", "Flagged anomalies are concentrated at the morning and evening load transitions, i.e. they reflect model fit rather than true faults.", "Anomaly rate by hour; compare with STL-residual and Isolation Forest detectors."],
    ["H8", "Signalling procedure duration (PCMD) is associated with dropped or missed calls.", "Kruskal-Wallis / KS tests of ProcedureDuration by call status and procedure."],
  ],
};

// ---------------- Section 2 ----------------
const review = {
  context: [
    "Mobile operators track service quality with a small set of standard indicators: call setup success, call drop rate, call completion and traffic volume, usually measured hourly per cell and summarised for the network busy hour. International QoS frameworks (for example ITU-T E.800) define these terms, and several regulators set explicit ceilings — India’s regulator, for instance, sets a network call drop benchmark of 2% or less.",
    "The reference approach for this solution is the open telco reliability accelerator pattern: stream CDR and PCMD telemetry into a medallion architecture, aggregate to minute, hour and day windows per tower, fit a Prophet model per tower, and flag observations outside the forecast interval as anomalies. This plan keeps that pattern and adds governance (validated KPIs), statistical testing, model benchmarking and a leadership report.",
  ],
  practical: [
    ["Busy-hour engineering", "Capacity is sized for the busiest hour, not the daily average. The busy-hour ratio and peak-hour forecast drive dimensioning (Erlang-B style)."],
    ["Statistical process control", "A p-chart on hourly drop rate gives control limits that separate normal variation from special-cause events (Montgomery)."],
    ["Forecasting practice", "Forecasts must be compared with naïve benchmarks and evaluated with scale-free errors such as MASE and WAPE (Hyndman & Athanasopoulos, FPP3)."],
    ["Prophet", "Additive model of trend, seasonality and holidays; strong on multiple seasonalities, but weak on abrupt step-shaped profiles and very short histories (Taylor & Letham, 2018)."],
    ["Decomposition", "STL separates trend, daily/weekly seasonality and remainder; robust residuals give a model-free anomaly detector (Cleveland et al., 1990)."],
    ["Unsupervised anomalies", "Isolation Forest flags multivariate outliers (volume, drop rate, mix) without labels (Liu, Ting & Zhou, 2008)."],
    ["Proportion inference", "Wilson score intervals give reliable confidence bounds for rates such as drop rate, even for small tower-hour counts."],
  ],
  audit: {
    intro: "Step 1 audit of the provided assets (Power BI model inspected live through the Desktop connection and on-disk TMDL; data profiled from the offline files). Updated after the Step 1.0 re-simulation.",
    rows: [
      ["Power BI model", "4 imported tables: cdr_stream_minute_gold (401,308 rows), cdr_stream_hour_gold (8,064), cdr_stream_day_gold (336), cdr_hour_forecast (9,072). 98 columns, 0 measures. Refreshed on the re-simulated data.", "No measures, no dimension tables, no relationships between facts. Six hidden auto date/time tables. Implicit column summarisation. Minute gold is sparse: minutes with no events have no row."],
      ["Power BI report", "One blank page (“Page 1”), Fluent 2 base theme.", "Replaced in Phase 5 by the 10-page leadership report (original kept in _backup\report_before_phase5)."],
      ["Gold data", "6 towers in California (Sacramento, San Diego, Oakland, San Jose, Los Angeles, San Francisco). Totals reconcile exactly across minute, hour and day grains (1,384,919 records). New: cdr_status_type_hour_gold (39,949 rows), pcmd_stream_hour_gold (24,191 rows), incident_log (4 incidents).", "Status × type and PCMD now available at hour grain; not yet loaded into Power BI (Phase 1)."],
      ["Silver / Bronze data", "Bronze 1,389,086 CDR and PCMD events. Silver rules remove 4,167 CDR rows (missing/unknown tower, missing status) and 2,778 PCMD rows (missing tower, zero duration).", "Silver files are large (≈170–200 MB); only gold aggregates go into Power BI."],
      ["Forecast", "Hourly Prophet per tower re-fitted on 8 weeks; 7-day horizon to 2 Jun; yhat, yhat_lower, yhat_upper (95%).", "4.1% of history tower-hours fall outside the 95% interval (close to the nominal 5%). Both volume incidents are caught; drop-rate and signalling incidents need other detectors."],
      ["R assets", "ETL script (now v3 with a documented simulation), two Quarto notebooks (pipeline, Prophet), Shiny app, impact analysis.", "Quarto CLI is not on the PATH; the Prophet notebook code was run via knitr::purl, so its HTML report was not regenerated."],
    ],
  },
  dataFindings: [
    `Window: ${facts.window}; ${facts.towers} towers; ${facts.records} records (${facts.calls} calls, ${facts.texts} texts).`,
    `Outcomes: answered ${facts.answered} (${facts.answerRate}), dropped ${facts.dropped} (${facts.dropRate}), missed ${facts.missed} (${facts.missRate}).`,
    "Towers differ: Los Angeles carries the most traffic (≈26%) and Sacramento the least (≈9%). Drop rate ranges from 2.4% (San Diego) to 4.7% (Oakland).",
    "Intraday: smooth curve with an overnight trough, a late-morning shoulder and an evening peak around 18:00–20:00 (≈6× the overnight level).",
    "Weekly: business towers (San Francisco, San Jose) fall ≈30–40% at weekends; leisure towers (Los Angeles, San Diego) rise ≈25–40% on Saturdays; Oakland and Sacramento are nearly flat.",
    "Load effect: drop rate rises from ≈1.5% in a tower’s quietest hours to ≈6% in its busiest. Calls drop more often than texts; dropped calls are much shorter (≈67 s vs ≈207 s answered).",
    "Signalling: PCMD procedure duration rises with load and with failed calls.",
    "Four injected incidents (ground truth in incident_log.csv): San Jose signalling slowdown (24–25 Apr), Oakland site outage (9 May 14:00–18:00), Sacramento gradual degradation (12–18 May), Los Angeles flash crowd (20 May 17:00–22:00).",
  ],
};

// ---------------- Section 3 ----------------
const methodology = {
  ti: [
    ["Data-coverage guard", "All time-intelligence measures return BLANK for dates after [Last Data Date] (and before the first date), so forecast-only days never show zero actuals."],
    ["Day-over-day (DoD)", "Records, drop rate and anomalies vs the previous day (DATEADD −1 DAY)."],
    ["Week-over-week (WoW)", "Same day last week (DATEADD −7 DAY); 49 of 56 days have a prior-week comparison."],
    ["Rolling windows", "Rolling 7-day totals and rates (DATESINPERIOD −7 DAY) and a 24-hour rolling drop rate at hour grain."],
    ["To-date", "Week-to-date and period-to-date cumulative totals."],
    ["Intraday profile", "Hour-of-day index (hour vs average hour), busy hour, peak share, daypart (Night / Morning / Business / Evening)."],
    ["Calendar profile", "Day-of-week and weekday/weekend comparisons."],
    ["Month-to-date", "MTD totals and May vs April comparison (April is the only full prior month)."],
    ["Not applicable", "Year-over-year and SAMEPERIODLASTYEAR are excluded: the data covers 8 weeks of one year. They can be enabled when longer history is loaded."],
  ],
  ts: [
    ["Exploratory profiling", "Hourly heatmaps (tower × hour), seasonal plots, distribution of tower-hour volume and drop rate."],
    ["Stationarity", "ADF and KPSS tests on hourly and daily series; differencing where required."],
    ["Autocorrelation", "ACF / PACF to confirm the 24-hour cycle and guide SARIMA orders."],
    ["Decomposition", "STL (period 24) to measure seasonal and trend strength and produce residuals."],
    ["Forecasting", "Prophet (daily seasonality; weekly only if supported), seasonal naïve, ETS and SARIMA, fitted per tower."],
    ["Back-testing", "Rolling-origin cross-validation (train ≥ 7 days, horizon 24–72 h); WAPE, MAPE, MASE, bias, interval coverage and width."],
    ["Anomaly detection", "Three detectors compared: forecast-interval breach (Prophet), robust z-score on STL residuals, and Isolation Forest on multivariate tower-hour features; plus CUSUM / change-point on drop rate."],
    ["Anomaly importance", "Distance outside the interval: lower − actual (fault-type, below range) or actual − upper (congestion, above range); ranked into severity bands."],
  ],
  stats: [
    "Proportion inference: Wilson 95% intervals for drop, miss and answer rates by tower, hour and day.",
    "Hypothesis tests: chi-square of homogeneity, two-proportion z-tests, Mann-Whitney U, Kruskal-Wallis, KS tests; Benjamini-Hochberg correction for multiple comparisons; effect sizes reported (Cramér’s V, Cohen’s h).",
    "Modelling: binomial GLM of drops on load, hour, tower and service type.",
    "SPC: p-chart control limits for hourly drop rate per tower.",
    "Verdicts: each hypothesis is labelled Supported, Partly Supported or Rejected, with data caveats.",
  ],
};

// ---------------- Section 4 ----------------
const pages = [
  ["1", "Executive Overview", "KPI tier (Records, Drop Rate, Answer Rate, Anomaly Hours, Forecast Next 7D, WAPE); daily trend with 7-day rolling drop rate; tower scorecard; narrative text.", "Is the network healthy today and what changed?"],
  ["2", "Reliability & Call Quality", "Answered / dropped / missed by tower and service type; drop rate p-chart with control limits; Wilson CI bars by tower; threshold breach list.", "Where is reliability below target, and is it real or noise?"],
  ["3", "Traffic & Time Intelligence", "Tower × hour heatmap; hour-of-day index; DoD / WoW variance; rolling 7-day; weekday vs weekend; daypart split.", "When is the network busiest and how is demand moving?"],
  ["4", "Towers & Geography", "Map sized by volume and coloured by drop rate; ranked tower table with conditional formatting; traffic share.", "Which locations need attention?"],
  ["5", "Forecast & Capacity", "Actual vs forecast with 95% band; next 7-day forecast by tower; peak-hour forecast vs capacity parameter; accuracy (WAPE, MASE, coverage) by model.", "Will any tower saturate, and how confident are we?"],
  ["6", "Anomaly Detection & Alerts", "Anomaly timeline (above / below range); anomaly log with importance and severity; anomaly rate by hour; detector agreement.", "What is out of pattern right now and how serious is it?"],
  ["7", "Signalling (PCMD)", "Procedure volume and duration by procedure and tower; P95 duration; slow-procedure rate; relation to call outcomes.", "Is the control plane contributing to failures?"],
  ["8", "Statistical Insights", "Hypothesis verdict table; tower risk score and tier; forecast model comparison; recommended maintenance windows (Python outputs).", "What does the evidence say, and what should we do?"],
  ["9", "Tower Drill-through", "Single-tower deep dive: hourly trend, forecast band, anomalies, signalling, scorecard.", "Everything about one tower on one page."],
  ["10", "Glossary", "Definitions of every KPI, formula, threshold and data caveat.", "Shared language for the board."],
];
const pageStandards = [
  "Red header band with page title and data-coverage text; global slicers (date range, tower, city, service type) synced across pages.",
  "KPI card tier at the top (4–6 cards with DoD / WoW deltas), then 4–8 core visuals per page.",
  "Single-axis charts; combo charts only where both series share a unit. Values formatted K / M; rates as % with one decimal; changes in basis points.",
  "Colour-blind-safe palette: brand red for the focus series and alerts, greys for context, a validated accessible palette for multi-series charts.",
  "Drill-through to Tower Detail from any tower visual; tooltips explain each KPI.",
  "As built (Phase 5): every visual title is the question it answers; the band shows the data window; KPI cards use the new card visual; anomaly severity uses status colours (High red, Medium amber, Low grey); line charts carry no point labels; text sizes raised for readability after review (visual titles 16pt, KPI values 32pt, KPI labels 14pt, tables and narrative 13pt, axes and legends 12–13pt, auto-shrinking of chart labels turned off; heatmap cells shown in thousands); long-text tables use fixed column widths so text wraps instead of scrolling; the alert table lists only tower-hours with an anomaly.",
  "Known limits: KPI cards show the value only (the planned reference line under each value did not render and was removed); the map's background tiles depend on the tenant's Azure Maps setting; Tower Detail shows “--” until it is opened by drill-through on a tower.",
];

// ---------------- Section 5 ----------------
const findings = {
  outcomes: [
    ["Governed KPI layer", "Every number on the report is defined once, documented and proven in Python."],
    ["Reliability baseline", "A defensible baseline per tower with confidence intervals and control limits, so teams act on special-cause events rather than noise."],
    ["Benchmarked forecasting", "Hourly and daily tower-load forecasts with ranges, compared with simple benchmarks so the chosen model is justified."],
    ["Calibrated alerting", "Anomaly bounds re-calibrated so the alert rate matches the intended level (≈5% at 95%), cutting false alarms."],
    ["Prescriptive actions", "Tower risk tiers, capacity headroom and recommended low-traffic maintenance windows."],
  ],
  early: [
    "Load drives drops: the network drop rate rises from 1.34% in each tower's quietest tenth of hours to 6.09% in its busiest; controlling for tower, daypart, day type and call mix, every +10 points of relative load multiplies the odds of a drop by 1.20 (H2 Supported).",
    "Oakland and Los Angeles are structurally worse: at the same load they carry about 1.9 times San Diego's odds of a drop, so their problem is coverage or equipment, not congestion (H3 Supported).",
    "Weekend effects are large but cancel out: business towers lose about 37% of traffic at weekends while leisure towers gain 26–30%, so the network total moves only −4.8% (H4 Partly Supported).",
    "Signalling latency is an early-warning signal: each +100 ms of average procedure time multiplies the odds of a drop by 1.50 after load is controlled (H8 Supported).",
    "ETS is the best forecaster (6.9% WAPE out of sample, significantly better than all others). Prophet (9.2%) loses to a simple weekly seasonal naïve (8.1%) (H6 Rejected), although it meets the 10% WAPE bar (H5 Supported). Per-daypart calibration lifts peak-hour interval coverage from 78% to 96%.",
    "The current anomaly logic is mostly noise: 5% precision, about 39 false flags a week, and it misses the signalling incident (H7 Partly Supported). A consensus of six detectors catches all four incidents with 41% precision and about 14 false flags a week.",
    "Capacity: Los Angeles' highest hour is its flash crowd (+190% over its clean 99th-percentile hour), so the maximum-hour baseline is misleading; on the clean baseline every tower's forecast busy hour sits at 89–93% of the assumed capacity.",
    "Risk: Los Angeles is High risk (72/100, robust to every alternative weighting) and Sacramento Medium (56); Oakland scores Low overall but has the largest structural reliability gap.",
  ],
  conclusion: "Reliability in this network is driven first by load and second by tower-specific weaknesses (Oakland, Los Angeles), with signalling latency as an early warning. The most valuable changes are operational: replace the forecast-interval alert with the consensus detector set, plan capacity on a clean busy-hour baseline with the calibrated ETS forecast, and act on the tower playbook (Los Angeles first, then Sacramento and Oakland). All findings come from simulated data with injected effects and must be re-confirmed on production telemetry.",
};

// ---------------- Section 6 ----------------
const goldColumns = [
  ["cdr_stream_minute_gold", "date", "DateTime", "Start of 1-minute window"],
  ["cdr_stream_hour_gold", "datetime", "DateTime", "Start of 1-hour window"],
  ["cdr_stream_day_gold", "datetime", "Date", "Calendar day"],
  ["all gold", "towerId", "Text", "Tower GUID (6 values)"],
  ["all gold", "answered / dropped / missed", "Int64", "Count of CDR events by call outcome"],
  ["all gold", "call / text", "Int64", "Count of CDR events by service type"],
  ["all gold", "totalRecords_CDR", "Int64", "Total CDR events (= answered + dropped + missed = call + text)"],
  ["all gold", "City / County / State", "Text", "Tower location"],
  ["all gold", "Latitude / Longitude", "Decimal", "Tower coordinates"],
  ["cdr_hour_forecast", "ds", "DateTime (UTC)", "Forecast hour"],
  ["cdr_hour_forecast", "y", "Int64", "Actual hourly records (blank for future hours)"],
  ["cdr_hour_forecast", "yhat / yhat_lower / yhat_upper", "Decimal", "Prophet forecast and 95% interval"],
  ["cdr_hour_forecast", "towerId", "Text", "Tower GUID"],
  ["cdr_hour_forecast", "training_date", "DateTime", "Model training timestamp"],
];

const targetModel = [
  ["Dim Date", "Dimension", "Date, Day, Day Name, Day of Week No, Weekday/Weekend, Week Start, Week No, Is Data Date, Is Forecast Date", "1 Apr – 2 Jun 2023 (history and forecast). Marked as date table. Built in Power Query."],
  ["Dim Time", "Dimension", "Time Key (minute of day), Hour, Hour Label, Daypart, Daypart Sort, Peak Flag", "1,440 rows. Sort keys in Power Query."],
  ["Dim Tower", "Dimension", "Tower Key, Tower ID, Tower Name (City), City, County, State, Latitude, Longitude", "6 rows; derived from silver/gold."],
  ["Fact CDR Hour", "Fact", "Date, Time Key, Tower Key, answered, dropped, missed, call, text, total", "Main reporting grain (8,064 rows)."],
  ["Fact CDR Minute", "Fact", "Same as hour at minute grain", "For intraday drill and validation (401,308 rows; sparse)."],
  ["Fact CDR Day", "Fact", "Same at day grain", "Kept for reconciliation and daily forecasting (decision Q3)."],
  ["Fact Forecast Hour", "Fact", "Date, Time Key, Tower Key, y, yhat, yhat_lower, yhat_upper, Is Future, Anomaly Type", "Anomaly Type and sort key set in Power Query."],
  ["Fact CDR Status-Type Hour (new)", "Fact", "Date, Time Key, Tower Key, status, type, records, avg duration", "New gold extract from silver CDR (status × type cross)."],
  ["Fact PCMD Hour (new)", "Fact", "Date, Time Key, Tower Key, ProcedureId, procedures, avg / P50 / P95 duration", "New gold extract from silver PCMD."],
  ["_Measures", "Measure table", "All measures, numbered display folders", "No columns of its own."],
  ["Helper tables", "Parameters", "Drop Rate Threshold (what-if, default 10%), Capacity per Hour (what-if), Metric Selector (field parameter), Anomaly Type sort", "Sort keys defined in Power Query."],
  ["Python Analytics (Phase 4)", "Fact / dim", "Tower Scorecard, Anomaly Log, ETS Forecast Hourly, Maintenance Windows, Hypothesis Verdicts, Detector Scorecard, Forecast Model Summary", "Loaded from _PythonNotebook\\outputs\\*.csv via the Python Outputs Folder parameter."],
];

// Measures catalogue: [folder, name, definition, format]
const measures = [
  ["00 Narrative", "Data Coverage Text", "“Data: <first> – <last>, <n> towers”", "Text"],
  ["00 Narrative", "Headline Reliability Text", "Dynamic sentence: drop rate, change vs prior day, worst tower", "Text"],
  ["00 Narrative", "Anomaly Status Text", "Count of anomalies in selection and most severe tower", "Text"],

  ["01 Volume & Traffic", "Total Records", "SUM of totalRecords_CDR", "#,0"],
  ["01 Volume & Traffic", "Total Calls", "SUM of call", "#,0"],
  ["01 Volume & Traffic", "Total Texts", "SUM of text", "#,0"],
  ["01 Volume & Traffic", "Answered", "SUM of answered", "#,0"],
  ["01 Volume & Traffic", "Dropped", "SUM of dropped", "#,0"],
  ["01 Volume & Traffic", "Missed", "SUM of missed", "#,0"],
  ["01 Volume & Traffic", "Avg Records per Hour", "AVERAGEX over date × hour of Total Records", "#,0.0"],
  ["01 Volume & Traffic", "Avg Records per Day", "AVERAGEX over dates of Total Records", "#,0"],
  ["01 Volume & Traffic", "Busy Hour Records", "MAXX over date × hour of Total Records", "#,0"],
  ["01 Volume & Traffic", "Busy Hour", "Hour with the highest records in selection", "Text"],
  ["01 Volume & Traffic", "Busy Hour Ratio", "Busy Hour Records ÷ Avg Records per Hour", "0.00x"],
  ["01 Volume & Traffic", "Peak Period Share", "Records in Peak Flag hours ÷ Total Records", "0.0%"],

  ["02 Reliability", "Drop Rate", "Dropped ÷ Total Records", "0.00%"],
  ["02 Reliability", "Miss Rate", "Missed ÷ Total Records", "0.00%"],
  ["02 Reliability", "Answer Rate", "Answered ÷ Total Records", "0.00%"],
  ["02 Reliability", "Failure Rate", "(Dropped + Missed) ÷ Total Records", "0.00%"],
  ["02 Reliability", "Call Drop Rate", "Dropped calls ÷ calls (status × type fact)", "0.00%"],
  ["02 Reliability", "Text Failure Rate", "Dropped + missed texts ÷ texts", "0.00%"],
  ["02 Reliability", "Drop Rate vs Network (bps)", "(Drop Rate − Drop Rate ALL towers) × 10,000", "+#,0;-#,0;0"],
  ["02 Reliability", "Drop Threshold Breach", "1 if Drop Rate > Drop Rate Threshold", "0"],
  ["02 Reliability", "Towers Above Threshold", "Count of towers breaching threshold", "#,0"],
  ["02 Reliability", "Tower-Hours Above Threshold", "Count of tower-hours breaching threshold", "#,0"],
  ["02 Reliability", "Avg Call Duration (s)", "Weighted average duration (status × type fact)", "#,0.0"],

  ["03 Service Mix", "Call Share", "Total Calls ÷ Total Records", "0.0%"],
  ["03 Service Mix", "Text Share", "Total Texts ÷ Total Records", "0.0%"],
  ["03 Service Mix", "Call to Text Ratio", "Total Calls ÷ Total Texts", "0.00"],

  ["04 Towers & Geography", "Active Towers", "DISTINCTCOUNT tower with records", "#,0"],
  ["04 Towers & Geography", "Tower Traffic Share", "Records ÷ Records for all towers (ALLSELECTED)", "0.0%"],
  ["04 Towers & Geography", "Tower Drop Rate Rank", "RANKX of Drop Rate across ALLSELECTED towers (1 = worst)", "#,0"],
  ["04 Towers & Geography", "Worst Tower", "Tower with highest drop rate in selection", "Text"],
  ["04 Towers & Geography", "Worst Tower Drop Rate", "MAXX over towers of Drop Rate", "0.00%"],
  ["04 Towers & Geography", "Traffic Concentration (HHI)", "Σ (tower share²)", "0.000"],

  ["05 Time Intelligence", "Last Data Date", "Last date with actual records (ignores forecast-only dates)", "dd mmm yyyy"],
  ["05 Time Intelligence", "First Data Date", "First date with actual records", "dd mmm yyyy"],
  ["05 Time Intelligence", "Records Prior Day", "Total Records, DATEADD −1 DAY, guarded", "#,0"],
  ["05 Time Intelligence", "Records DoD %", "(Records − Prior Day) ÷ Prior Day", "+0.0%;-0.0%"],
  ["05 Time Intelligence", "Records Same Day LW", "DATEADD −7 DAY, guarded", "#,0"],
  ["05 Time Intelligence", "Records WoW %", "(Records − Same Day LW) ÷ Same Day LW", "+0.0%;-0.0%"],
  ["05 Time Intelligence", "Records Rolling 7D", "DATESINPERIOD −7 DAY, guarded", "#,0"],
  ["05 Time Intelligence", "Records WTD", "Week-to-date (week starts Monday)", "#,0"],
  ["05 Time Intelligence", "Records Cumulative", "Running total to current date", "#,0"],
  ["05 Time Intelligence", "Drop Rate Prior Day", "Drop Rate, DATEADD −1 DAY", "0.00%"],
  ["05 Time Intelligence", "Drop Rate DoD (bps)", "(Drop Rate − Prior Day) × 10,000", "+#,0;-#,0;0"],
  ["05 Time Intelligence", "Drop Rate Same Day LW", "Drop Rate, DATEADD −7 DAY", "0.00%"],
  ["05 Time Intelligence", "Drop Rate WoW (bps)", "(Drop Rate − Same Day LW) × 10,000", "+#,0;-#,0;0"],
  ["05 Time Intelligence", "Drop Rate Rolling 7D", "Rolling 7-day dropped ÷ rolling 7-day records", "0.00%"],
  ["05 Time Intelligence", "Hour of Day Index", "Records in hour ÷ average hourly records (ALL hours)", "0.00"],
  ["05 Time Intelligence", "Weekend vs Weekday Volume %", "Avg weekend day ÷ avg weekday day − 1", "+0.0%;-0.0%"],

  ["06 Forecast & Capacity", "Forecast Records", "SUM yhat", "#,0"],
  ["06 Forecast & Capacity", "Forecast Lower", "SUM yhat_lower", "#,0"],
  ["06 Forecast & Capacity", "Forecast Upper", "SUM yhat_upper", "#,0"],
  ["06 Forecast & Capacity", "Actual Records (Forecast Table)", "SUM y (history only)", "#,0"],
  ["06 Forecast & Capacity", "Forecast Error", "Actual − Forecast (history hours only)", "+#,0;-#,0;0"],
  ["06 Forecast & Capacity", "Forecast Abs Error", "Σ |y − yhat| (history)", "#,0"],
  ["06 Forecast & Capacity", "WAPE", "Σ|y − yhat| ÷ Σ y", "0.0%"],
  ["06 Forecast & Capacity", "MAPE", "Average of |y − yhat| ÷ y over tower-hours", "0.0%"],
  ["06 Forecast & Capacity", "Forecast Bias %", "Σ(yhat − y) ÷ Σ y", "+0.0%;-0.0%"],
  ["06 Forecast & Capacity", "Interval Coverage %", "Share of history tower-hours within [lower, upper]", "0.0%"],
  ["06 Forecast & Capacity", "Avg Interval Width", "Average (upper − lower)", "#,0.0"],
  ["06 Forecast & Capacity", "Forecast Next 7D", "SUM yhat for future hours", "#,0"],
  ["06 Forecast & Capacity", "Forecast Busy Hour Load", "MAX tower-hour yhat_upper in future window", "#,0"],
  ["06 Forecast & Capacity", "Capacity Utilisation %", "Forecast Busy Hour Load ÷ Capacity per Hour parameter", "0.0%"],
  ["06 Forecast & Capacity", "Capacity Headroom %", "1 − Capacity Utilisation %", "0.0%"],

  ["07 Anomaly Detection", "Anomaly Hours", "Count of history tower-hours outside the interval", "#,0"],
  ["07 Anomaly Detection", "Anomaly Rate %", "Anomaly Hours ÷ history tower-hours", "0.0%"],
  ["07 Anomaly Detection", "Above-Range Anomalies", "y > yhat_upper (congestion / flash crowd)", "#,0"],
  ["07 Anomaly Detection", "Below-Range Anomalies", "y < yhat_lower (fault / signalling loss)", "#,0"],
  ["07 Anomaly Detection", "Anomaly Importance", "Σ distance outside the interval", "#,0"],
  ["07 Anomaly Detection", "Avg Anomaly Severity", "Anomaly Importance ÷ Anomaly Hours", "#,0.0"],
  ["07 Anomaly Detection", "Towers with Anomalies", "Distinct towers with ≥1 anomaly", "#,0"],
  ["07 Anomaly Detection", "Last Anomaly Time", "Latest anomaly timestamp in selection", "dd mmm hh:nn"],

  ["08 Statistics", "Drop Rate CI Lower", "Wilson 95% lower bound", "0.00%"],
  ["08 Statistics", "Drop Rate CI Upper", "Wilson 95% upper bound", "0.00%"],
  ["08 Statistics", "p-Chart Centre Line", "Network drop rate (ALLSELECTED)", "0.00%"],
  ["08 Statistics", "p-Chart UCL", "p̄ + 3·√(p̄(1−p̄)/n)", "0.00%"],
  ["08 Statistics", "p-Chart LCL", "max(0, p̄ − 3·√(p̄(1−p̄)/n))", "0.00%"],
  ["08 Statistics", "Out of Control Flag", "1 if Drop Rate outside [LCL, UCL]", "0"],
  ["08 Statistics", "Drop Rate Z-Score", "(p − p̄) ÷ √(p̄(1−p̄)/n)", "0.00"],
  ["08 Statistics", "Hourly Records Std Dev", "STDEVX.S over tower-hours", "#,0.0"],
  ["08 Statistics", "Hourly Records CV", "Std Dev ÷ Avg Records per Hour", "0.0%"],
  ["08 Statistics", "Hourly Records Median", "MEDIANX over tower-hours", "#,0"],

  ["09 Signalling (PCMD)", "PCMD Procedures", "SUM procedures", "#,0"],
  ["09 Signalling (PCMD)", "Avg Procedure Duration (ms)", "Weighted average duration", "#,0.0"],
  ["09 Signalling (PCMD)", "P95 Procedure Duration (ms)", "From P95 column (max over selection at hour grain)", "#,0.0"],
  ["09 Signalling (PCMD)", "Slow Procedure Rate", "Procedures above duration threshold ÷ procedures", "0.0%"],

  ["10 Python Analytics", "Tower Risk Score", "From Python scorecard (Phase 4)", "0.00"],
  ["10 Python Analytics", "High-Risk Towers", "Towers in High risk tier", "#,0"],
  ["10 Python Analytics", "Best Model WAPE", "Lowest back-test WAPE across models", "0.0%"],
  ["10 Python Analytics", "Python Anomaly Count", "Consensus anomalies from Python detectors", "#,0"],

  ["99 Helpers", "Drop Rate Threshold", "What-if parameter value (default 10%)", "0.0%"],
  ["99 Helpers", "Capacity per Hour", "What-if parameter value", "#,0"],
  ["99 Helpers", "Selected Metric Title", "Title text for field-parameter visuals", "Text"],
];

const techniques = [
  // [technique, purpose, data, tool, priority]
  ["KPI framework & time intelligence", "Governed volume, reliability, DoD/WoW, rolling metrics", "Gold hour/day, Dim Date", "Power BI", "P1"],
  ["Descriptive statistics & profiling", "Distributions, central tendency, spread by tower/hour", "Gold minute/hour", "Python", "P1"],
  ["Wilson confidence intervals", "Reliable bounds on drop/miss rates", "Gold hour", "Both", "P1"],
  ["SPC p-chart (Laney p′ for overdispersion)", "Separate special-cause from normal variation", "Gold hour / day", "Both", "P1"],
  ["Chi-square / two-proportion z-tests", "Test drop-rate differences (tower, peak, weekend) — H2–H4", "Gold hour, silver CDR", "Python", "P1"],
  ["Binomial GLM (logistic)", "Drivers of drop probability: load, hour, tower, type", "Silver CDR / status×type hour", "Python", "P2"],
  ["Stationarity tests (ADF, KPSS)", "Choose model form and differencing", "Gold hour/day", "Python", "P1"],
  ["ACF / PACF", "Confirm cycle length, guide SARIMA orders", "Gold hour", "Python", "P2"],
  ["STL decomposition", "Seasonal / trend strength; residuals for anomalies", "Gold hour", "Python", "P1"],
  ["Prophet forecasting (hour & day)", "Tower load forecast with ranges — H5", "Gold hour/day", "Python", "P1"],
  ["Benchmarks: seasonal naïve, ETS, SARIMA (as harmonic regression + AR errors)", "Justify model choice — H6", "Gold hour", "Python", "P1"],
  ["Rolling-origin cross-validation", "Honest accuracy: WAPE, MASE, coverage", "Gold hour", "Python", "P1"],
  ["Interval calibration", "Bring alert rate to the nominal level", "Forecast outputs", "Python", "P1"],
  ["Forecast-interval anomaly detection", "Above/below-range alerts with importance", "Forecast hour", "Both", "P1"],
  ["Robust z-score on STL residuals", "Model-free anomaly detector — H7", "Gold hour", "Python", "P2"],
  ["Isolation Forest", "Multivariate tower-hour outliers", "Gold hour + PCMD hour", "Python", "P2"],
  ["CUSUM / change-point detection", "Detect sustained shifts in drop rate", "Gold hour", "Python", "P3"],
  ["Non-parametric tests (KS, Kruskal-Wallis)", "Signalling duration vs outcomes — H8", "Silver PCMD + CDR", "Python", "P2"],
  ["Tower clustering (k-means on hourly profile)", "Group towers by demand shape", "Gold hour", "Python", "P3"],
  ["Tower risk scoring", "Composite of drop rate, anomalies, utilisation, trend", "All outputs", "Python → Power BI", "P1"],
  ["Capacity headroom & busy-hour planning", "Flag towers near saturation", "Forecast + parameter", "Both", "P1"],
  ["Maintenance window optimisation", "Pick lowest-load, lowest-risk hours per tower", "Forecast hour", "Python → Power BI", "P2"],
  ["Narrative / smart text", "Plain-English headline per page", "Measures", "Power BI", "P2"],
];

const roadmap = [
  ["0", "Discovery & Plan", "Asset audit, pillars, techniques catalogue, roadmap, this living document", "Plan signed off; open questions resolved"],
  ["1", "Model Foundations", "Star schema (Date / Time / Tower, facts), new gold extracts (status×type, PCMD hour), auto date/time off, `_Measures` with ~95 measures, descriptions, format strings, data guards; DAX tests by date, hour, tower, type; TMDL saved — done", "Every measure returns expected values; TMDL on disk reflects all changes"],
  ["2", "DAX Validation", "`_daxValidation\\`: measures_catalog.json/.csv, queries.dax, reference outputs + manifest, dax_engine.py, 00_dax_validation.ipynb, scorecard, discrepancy log", "100% of measures pass at 1e-9 tolerance"],
  ["3", "Python Analytics", "`_PythonNotebook\\`: notebooks 01–08, parquet data layer, data dictionary, images, outputs, requirements, README", "All notebooks run clean top-to-bottom; hypothesis verdicts recorded"],
  ["4", "Integrate into Power BI", "Python Analytics tables loaded via Power Query (sort keys in PQ), relationships, folder `10 Python Analytics`, reconciliation queries — done (Statistical Insights page moved to Phase 5)", "Slicers filter both ways with no visual errors; totals reconcile with Python"],
  ["5", "Leadership Report", "CorporateRed.json theme, `_staging\\build_report.py`, 10 PBIR pages (including Statistical Insights), schema validation, backup, removal of blank page — done", "All pages load with no visual errors and pass executive review"],
  ["6", "Documentation", "Master .docx and .pdf in `_doc\\` with TMDL-derived dictionaries, figures, verdicts, playbook, operations guide — done", "Every object documented; TOC updates cleanly"],
  ["7", "Handover", "Runbook: refresh, re-score, re-validate, change management — done (README.md, health_check.py)", "Owner accepts handover"],
];

const folders = [
  ["_doc\\", "Living plan and final solution documents (.docx, .pdf); _build\\ holds the document generator"],
  ["_backup\\", "Model and report backups before every change (report_before_<change>, model_before_<change>)"],
  ["_daxValidation\\", "00_dax_validation.ipynb, dax_engine.py, queries.dax, measures_catalog.json/.csv"],
  ["_daxValidation\\reference\\", "DAX query outputs from Power BI + manifest (row counts, SHA-256)"],
  ["_daxValidation\\results\\", "Scorecard, discrepancy log, coverage report"],
  ["_PythonNotebook\\", "Notebooks 01–08, requirements.txt, README.md, src\\ (shared helpers: io, palette, plotting, stats)"],
  ["_PythonNotebook\\data\\", "Clean parquet layer + data_dictionary.md (reads offline data from ..\\data\\)"],
  ["_PythonNotebook\\images\\", "Exported figures, prefixed by notebook number (e.g. 05_forecast_tower_sacramento.png)"],
  ["_PythonNotebook\\outputs\\", "tower_scorecard.csv, anomaly_log.csv, forecast_benchmark.csv, hypothesis_verdicts.csv"],
  ["_staging\\", "build_report.py, CorporateRed.json, generated PBIR pages before copy-in"],
  ["data\\gold\\", "Existing gold files + new cdr_status_type_hour_gold.csv and pcmd_stream_hour_gold.csv"],
];

const notebooks = [
  ["01_data_preparation", "Ingest bronze/silver/gold; rebuild gold and new extracts; reconcile to DAX totals; parquet + dictionary"],
  ["02_reliability_profile", "Descriptive statistics, distributions, Wilson CIs, p-charts; H3, H4"],
  ["03_reliability_drivers", "Chi-square, z-tests, binomial GLM of drops on load/hour/tower/type; H2"],
  ["04_time_series_structure", "Stationarity, ACF/PACF, STL, seasonal strength; H1"],
  ["05_forecasting_benchmark", "Prophet vs seasonal naïve, ETS, SARIMA; rolling-origin CV; calibration; H5, H6"],
  ["06_anomaly_detection", "Interval breach, STL robust-z, Isolation Forest, CUSUM; detector agreement; H7"],
  ["07_signalling_pcmd", "Procedure duration distributions and tests vs call outcome; H8"],
  ["08_capacity_and_prescriptive", "Tower risk score and tiers, capacity headroom, maintenance windows, consolidated outputs"],
];

const standards = [
  ["Semantic model", "All measures in `_Measures`; numbered display folders; description and format string on every measure; DIVIDE for ratios; VAR for readability; no implicit measures (discourage implicit measures on); fact keys hidden; auto date/time off; Dim Date marked as date table."],
  ["Time intelligence", "Guard every time-shifted measure with [First Data Date] / [Last Data Date]; DATESINPERIOD and DATEADD on Dim Date only."],
  ["DAX pitfalls", "Avoid CALCULATE table-filter arguments that evaluate before context transition (seen during this audit); use CALCULATETABLE or row-context patterns. Use ALLSELECTED for shares and ranks."],
  ["Change control", "Back up TMDL/PBIR before each change; close Desktop for offline edits; save and re-open after live edits; confirm TMDL on disk; ask approval before changing logic."],
  ["Python", "Python 3.12 virtual environment; pinned requirements.txt; relative paths; random seed 42; shared helpers in src\\; notebooks follow Introduction & Hypotheses → Review → Methodology → Analysis → Conclusion → Recommendations."],
  ["Validation", "Python replicates Power Query types and rules; DAX BLANK semantics and rounding mirrored in dax_engine.py; tolerance 1e-9."],
  ["Visuals", "Colour-blind-safe palette, single axis, direct labels for ≤4 series, legends otherwise; every chart checked for clipping and overlaps; K / M formatting."],
  ["Documentation", "Dictionaries generated from TMDL by script, never from memory; this document updated at the end of each phase with a change-log entry."],
];

const risks = [
  ["Simulated data", "Medium", "Re-simulated (ETL v3) with documented, realistic effects and incidents. Findings describe the simulation design; state this caveat on every page and in every notebook."],
  ["Forecast model change", "Low", "Resolved in Phase 4 with approval: ETS drives forward-looking measures; Prophet measures kept in a labelled Reference subfolder."],
  ["1:1 relationship filter behaviour", "Low", "Tower <-> Tower Scorecard is 1:1 and two-way, so a Risk Tier filter behaves like a Tower filter (REMOVEFILTERS('Tower') clears it). Documented and mirrored in the validation engine; report visuals should slice by Tower or Risk Tier, not compare them in one visual."],
  ["Short history (8 weeks)", "Medium", "No YoY; month-over-month only May vs April. Time intelligence uses DoD, WoW, rolling 7-day and MTD; 8 weekly cycles support weekly seasonality; hold out the last week for testing; give forecast ranges, not single numbers."],
  ["Forecast interval calibration", "Low", "4.1% breach rate after the re-fit (nominal 5%). Re-check on the hold-out week in Phase 3."],
  ["Python environment", "Low", "Resolved: project .venv on Python 3.12 with pinned requirements and a registered kernel. Run notebooks with `python -m nbconvert` so the system Jupyter on PATH is not used."],
  ["Time zones", "Medium", "Forecast `ds` is UTC (‘Z’) while gold timestamps are naive. Standardise in Power Query and Python before joining."],
  ["Model overwrite", "Medium", "Desktop can overwrite offline TMDL/PBIR edits. Close Desktop for offline edits; save and verify TMDL after live edits."],
  ["Large silver files (75–90 MB)", "Low", "Aggregate to gold extracts outside Power BI; keep only aggregates in the model."],
  ["Capacity baseline includes incidents", "Low", "Resolved in Phase 4 with approval: Capacity per Hour uses each tower's clean 99th-percentile hour; the max-hour version is kept as a labelled reference. Capacity remains an assumption (1.25x) until engineering figures are supplied."],
  ["Service Type filter scope", "Low", "Service Type lives on Call Outcomes Hourly, so it filters call-outcome measures only. Report pages will place it only where it applies."],
  ["Sparse minute gold", "Low", "Minutes with no events have no row (401,308 of 483,840). Per-minute averages must divide by calendar minutes, not rows; mirrored in DAX and Python."],
];

const openQuestions = [
  ["Q1", "Data realism", "Re-simulate first. The ETL simulation will be updated to add tower differences, load-driven drops and injected incidents, then bronze/silver/gold regenerated before modelling. Section 2.4 figures describe the original data and will be refreshed.", "Resolved"],
  ["Q2", "New gold extracts", "Yes. Add cdr_status_type_hour_gold.csv and pcmd_stream_hour_gold.csv.", "Resolved"],
  ["Q3", "Model shape", "Star schema (Dim Date / Time / Tower), auto date/time off, day-grain fact kept.", "Resolved"],
  ["Q4", "Thresholds", "Drop-rate alert threshold 10%, adjustable through a what-if parameter. Capacity per hour defaults to 1.25 × observed busy hour, also adjustable.", "Resolved"],
  ["Q5", "Forecast ownership", "After benchmarking (Phase 3) ETS was chosen: forward-looking forecast and capacity measures use the calibrated ETS forecast; the R Prophet table remains for historical fit and as a labelled reference (approved 7 Nov 2026).", "Resolved"],
  ["Q6", "Phase numbering", "Phases renumbered 0–7 in order, as in this plan.", "Resolved"],
  ["Q7", "Report scope", "10-page outline accepted and built; the blank page was removed in Phase 5.", "Resolved"],
  ["Q8", "Currency / units", "Default adopted: operational KPIs only; no monetary estimates.", "Resolved (default)"],
];

const signoff = [
  ["Solution Owner", "Ishmael", "Approved", "7 Nov 2026"],
  ["Network Operations Lead", "", "", ""],
  ["Analytics Lead", "", "", ""],
];

module.exports = { facts, docControl, phaseTracker, overview, review, methodology, pages, pageStandards, findings, goldColumns, targetModel, measures, techniques, roadmap, folders, notebooks, standards, risks, openQuestions, signoff };
