# telco-network-reliability-analysis

Network reliability analytics for six California towers: a Power BI semantic model and 10-page leadership report, eight Python analytics notebooks, and a Python re-implementation that validates every DAX measure.

This file is the **handover runbook**. The full specification, findings and dictionaries are in `_doc\Network_Reliability_Solution_Documentation.pdf` (79 pages). The phase-by-phase log is in `_doc\Network_Reliability_Solution_Plan.pdf`.

## What is here

| Area | Location | What it is |
|---|---|---|
| Report | `Dashboard.pbip`, `Dashboard.Report\` | 10-page leadership report (PBIR). Open `Dashboard.pbip` in Power BI Desktop. |
| Semantic model | `Dashboard.SemanticModel\` | 22 tables, 146 measures in numbered display folders, 26 relationships (TMDL). |
| Data pipeline | `telco_etl_offline.R`, `data\` | R ETL: simulated CDR/PCMD data, bronze > silver > gold CSV files. Only `data\gold\` (about 55 MB) is in git; run the ETL script to recreate `bronze\` and `silver\` (about 720 MB). |
| Reference forecast | `02_Forecasting_with_Prophet.qmd` | R Prophet forecast written to `data\gold\cdr_hour_forecast.csv`. |
| Python analytics | `_PythonNotebook\` | Notebooks 01-08, shared helpers, parquet layer, outputs loaded into Power BI, figures. |
| DAX validation | `_daxValidation\` | Re-computes every measure in Python and compares with Power BI to 1e-9. |
| Report generator | `_staging\build_report.py`, `_brief\report-spec.md` | Builds the report pages from the approved spec. |
| Documentation | `_doc\`, `_doc\_build\` | Solution document, plan and the decision-science report for senior management (.docx, .pdf), and the scripts that generate them. |
| Backups | `_backup\` | Model, data and report copies taken before each change (git-ignored). |

## Set up on a new machine

1. Install Power BI Desktop, R (with `data.table`, `prophet`), Python 3.12 and Node.js.
2. Create the Python environment from the project root:

```bash
py -3.12 -m venv .venv
```

```bash
.venv/Scripts/python -m pip install -r _PythonNotebook/requirements.txt -r _daxValidation/requirements.txt
```

```bash
.venv/Scripts/python -m ipykernel install --user --name telco-reliability --display-name "Python (telco-reliability)"
```

3. Install the document generator's packages: `cd _doc/_build` then `npm install`.
4. Open `Dashboard.pbip`. If the project folder moved, change the two parameters in Power Query (Transform data > Manage parameters): `Gold Folder` and `Python Outputs Folder`. They are the only places paths are set.
5. DAX validation also needs DAX Studio (it provides the ADOMD client in `C:\Program Files\DAX Studio\bin`).

## Routine tasks

Run everything from the project root.

| Task | Steps | When |
|---|---|---|
| Check the solution is consistent | `.venv/Scripts/python health_check.py` (read-only; 16 checks, exit code 1 on failure) | Before and after any change |
| Refresh network data | Run `telco_etl_offline.R`; run the Prophet notebook code; in Desktop click Refresh, then save | Each data load |
| Refresh Python analytics | `.venv/Scripts/python _PythonNotebook/run_notebooks.py`; in Desktop refresh the Python Analytics tables, then save | Weekly risk review; monthly benchmark and detector re-baseline |
| Re-validate measures | `build_queries.py` > `export_reference.ps1` > execute `00_dax_validation.ipynb` (see `_daxValidation\README.md`); release only at 100% | After any measure change or data reshape |
| Change the report | Edit `_brief\report-spec.md`, run `_staging\build_report.py`, validate with `powerbi-report-author validate`, copy pages into `Dashboard.Report`, reload Desktop | As needed |
| Rebuild the documents | `_doc\_build\extract_tmdl.py`, `make_diagrams.py`, `prepare_doc_data.py`, `node build_solution.js`, `node build_plan.js`, then `powershell -File _doc/_build/finalise_docs.ps1` (Word updates the contents and exports PDFs). Decision-science report: capture pages with `preview --screenshot _doc/_build/ds_images/pages --all-pages --scale 3`, then run `crop_visuals.py`, `make_data_profiles.py`, `make_ds_tables.py`, `node build_decision.js` and `finalise_docs.ps1 -Files _doc\Network_Reliability_Decision_Science_Report.docx` | After any model, report or notebook change |

## Change rules

- **Back up first** to `_backup\<area>_before_<change>_<date>`.
- **Live model edits:** save in Desktop straight away, then confirm the TMDL on disk changed (`health_check.py`).
- **Offline TMDL or PBIR edits:** close Desktop first, or its next save will overwrite your files.
- **Logic changes** (measure DAX, relationships, sources) need approval and a re-validation run. `health_check.py` fails if a saved measure differs from the validated set.
- Sort keys belong in Power Query, not in calculated columns.
- Forecasts are always shown as ranges. Capacity uses the clean p99 baseline, never the maximum hour.

## Known limits and open items

| Item | Impact | Next step |
|---|---|---|
| Data is simulated (injected effects and four incidents) | Findings show the method works, not production effect sizes | Point the pipeline at production telemetry, re-run notebooks and re-validate |
| Capacity is assumed (1.25 x clean p99 hour) | Utilisation is an early warning, not an investment signal | Load engineering capacity per tower into the model |
| CDR and PCMD share no call ID | Signalling effects are measured per tower-hour, not per call | Ask data engineering for a shared identifier |
| Prophet coverage varies a little between runs | Verdict text can move by a few tenths of a point | Expected; ETS (production model) is deterministic |
| KPI cards show the value only | No comparison line under KPI values | Revisit when the card reference-label format is supported by the generator |
| Map background tiles | Depend on the tenant's Azure Maps setting | Enable Azure Maps for the tenant if tiles are blank |
| Not published | Report runs locally from the PBIP | Publish to a workspace when approved |
| Generated images are not in git (`_staging\Dashboard.Report`, `_doc\_build\report_images`, `ds_images\pages`, `ds_images\visuals`) | Rebuilding the documents on a fresh clone needs new screenshots from Power BI Desktop | Capture them with the preview commands in Routine tasks; the finished .docx and .pdf files are in git |

## Lessons learned

See section 7.6 of the solution document. The most important: save after live edits; close Desktop before offline edits; a one-to-one two-way relationship (Tower to Tower Scorecard) means `REMOVEFILTERS('Tower')` also clears Tower Scorecard filters; never present a forecast as a single number.
