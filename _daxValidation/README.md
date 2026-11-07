# DAX Validation (Phase 2)

Proves that every DAX measure in `Dashboard.SemanticModel` returns the same value as an independent Python calculation from the offline gold data (`data/gold/`).

## Files

| File | Purpose |
|---|---|
| `build_queries.py` | Reads the saved TMDL and writes `measures_catalog.json/.csv`, `model_catalog.json`, `grains.json` and `queries.dax` (one query per reporting grain, all measures). |
| `export_reference.ps1` | Runs `queries.dax` against the open Power BI Desktop model and writes `reference/*.csv` plus `reference/manifest.json` (rows, columns, SHA-256). |
| `dax_engine.py` | Rebuilds the model tables with the Power Query rules and re-implements every measure in Python with DAX semantics. |
| `reconcile.py` | Cell-by-cell comparison (tolerance 1e-9, scaled by the reference value; exact for text and dates). |
| `00_dax_validation.ipynb` | Integrity checks, row counts, reconciliation, diagnosis, coverage and exports. |
| `results/` | `summary.json`, scorecards (by measure, grain, folder), `discrepancy_log.csv`, `coverage_report.csv`, `remediation_log.csv`. |

## Re-validate after a measure change

1. Save the model in Power BI Desktop (Ctrl+S) and keep it open.
2. Add or update the matching function in `dax_engine.py`.
3. Run, from the project root:

```bash
.venv/Scripts/python _daxValidation/build_queries.py
```

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File _daxValidation/export_reference.ps1
```

```bash
cd _daxValidation && ../.venv/Scripts/python -m nbconvert --to notebook --execute --inplace 00_dax_validation.ipynb
```

Use `python -m nbconvert` (not the `jupyter` launcher) so the notebook runs in the project environment. The export script needs DAX Studio's ADOMD client at `C:\Program Files\DAX Studio\bin`.

## Engine behaviours that mirror DAX

- BLANK is `None`; NaN is a real value (e.g. `STDEVX.S` of one row). `SUM` of no rows is BLANK; `DIVIDE` returns BLANK for a BLANK or zero denominator.
- Filters on `'Date'[Date]` (a marked date table) replace every other Date filter, as in `DATEADD`, `DATESINPERIOD`, `DATESMTD`.
- `KEEPFILTERS` intersects; `REMOVEFILTERS` clears; `ALLSELECTED` restores the query-level filters only.
- `FORMAT` rounds half away from zero and chooses the +/-/zero section after rounding.
- Power Query `Number.Round(x, 4)` uses round-half-to-even after scaling (`numpy.round`).
- A 1:1 relationship puts each table in the other's expanded table, so `REMOVEFILTERS('Tower')` / `ALLSELECTED('Tower')` also clear filters on `Tower Scorecard`.

## Latest result (Phase 4)

146 of 146 measures, 102,492 of 102,492 cells across 20 grains (including the Python Analytics tables); largest difference 3.5e-10; no DAX logic bugs; five engine behaviours mirrored (see `results/remediation_log.csv`).

The engine also loads `_PythonNotebook/outputs` (`load_model(gold, outputs)`). `build_queries.py` accepts an optional TMDL folder, e.g. a live-model export, so references can be refreshed before the model is saved.
