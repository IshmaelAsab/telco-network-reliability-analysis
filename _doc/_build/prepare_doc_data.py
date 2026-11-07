"""Collect everything the solution document needs into doc_data.json.

Every item is read from a project file (spec, notebooks, outputs, TMDL catalog, disk),
never typed from memory. Run from the project root after extract_tmdl.py:
    .venv/Scripts/python _doc/_build/prepare_doc_data.py
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NB = ROOT / "_PythonNotebook"
CAT = json.loads((HERE / "model_catalog.json").read_text(encoding="utf-8"))


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


# ---------------------------------------------------------------- report pages (approved spec + built PBIR)
spec = (ROOT / "_brief" / "report-spec.md").read_text(encoding="utf-8")
brief = yaml.safe_load(re.search(r"```yaml\n(.*?)```", spec, re.S).group(1))["Design Brief"]
pbir_pages = {}
for pj in (ROOT / "Dashboard.Report" / "definition" / "pages").glob("*/page.json"):
    meta = json.loads(pj.read_text(encoding="utf-8"))
    pbir_pages[meta["displayName"]] = len(list((pj.parent / "visuals").glob("*/visual.json")))
pages = []
for p in brief["pages"]:
    pl = p["layout_contract"]["placements"]
    title = next((x.get("text") for x in pl if x["id"] == "page_title"), "")
    kpis = [x["purpose"] for x in pl if x["kind"] == "cardVisual" and isinstance(x.get("field_bindings"), dict)]
    kpi_names = [x["field_bindings"]["value"].split("[")[1].rstrip("]") for x in pl
                 if x["kind"] == "cardVisual" and isinstance(x.get("field_bindings"), dict)]
    visuals = [{"kind": x["kind"], "question": x.get("purpose", "")} for x in pl
               if x["kind"] not in ("slicer", "actionButton") and x["id"] != "page_title"
               and not (x["kind"] == "cardVisual" and isinstance(x.get("field_bindings"), dict))]
    slicers = [x["field_bindings"] for x in pl if x["kind"] == "slicer"]
    pages.append({"name": p["name"], "role": p.get("role", ""), "archetype": p.get("archetype", ""),
                  "layout": p.get("layout_summary", ""), "headline": title, "kpis": kpi_names,
                  "visuals": visuals, "slicers": slicers, "built_visuals": pbir_pages.get(p["name"])})

# ---------------------------------------------------------------- notebooks: conclusions and recommendations
def md_section(src, heading):
    lines, keep = [], False
    for line in src.splitlines():
        if line.startswith("# %%"):
            if keep and lines:
                break
            continue
        if line.startswith("# ## "):
            keep = line[5:].strip().startswith(heading)
            continue
        if keep and line.startswith("# - "):
            lines.append(line[4:].strip())
        elif keep and line.startswith("#   ") and lines:
            lines[-1] += " " + line[4:].strip()
    return lines


notebooks = []
for src in sorted((NB / "notebooks_src").glob("0*.py")):
    text = src.read_text(encoding="utf-8")
    title = next((l[4:].strip() for l in text.splitlines() if l.startswith("# # ")), src.stem)
    notebooks.append({"id": src.stem, "title": title, "conclusion": md_section(text, "Conclusion"),
                      "recommendations": md_section(text, "Recommendations"),
                      "images": sorted(p.name for p in (NB / "images").glob(src.stem[:2] + "_*.png"))})

# ---------------------------------------------------------------- outputs dictionary
model_cols = {}
for c in CAT["columns"]:
    model_cols.setdefault(norm(c["name"]), c["description"])
loaded = {"tower_scorecard.csv": "Tower Scorecard", "anomaly_log.csv": "Anomaly Log",
          "python_forecast_hourly.csv": "ETS Forecast Hourly", "maintenance_windows.csv": "Maintenance Windows",
          "hypothesis_verdicts.csv": "Hypothesis Verdicts", "detector_scorecard.csv": "Detector Scorecard",
          "forecast_model_summary.csv": "Forecast Model Summary"}
manual = json.loads((HERE / "outputs_dictionary.json").read_text(encoding="utf-8"))
outputs = []
for f in sorted((NB / "outputs").glob("*.csv")):
    df = pd.read_csv(f)
    info = manual["files"].get(f.name, {})
    cols = []
    for c in df.columns:
        desc = manual["columns"].get(f.name, {}).get(c) or manual["columns"].get("*", {}).get(c) or model_cols.get(norm(c), "")
        cols.append({"name": c, "dtype": str(df[c].dtype), "description": desc})
    outputs.append({"file": f.name, "rows": len(df), "notebook": info.get("notebook", ""), "purpose": info.get("purpose", ""),
                    "model_table": loaded.get(f.name, "not loaded (analysis output)"), "columns": cols})

# ---------------------------------------------------------------- results tables
out = NB / "outputs"
verdicts = pd.read_csv(out / "hypothesis_verdicts.csv").fillna("").to_dict("records")
detectors = pd.read_csv(out / "detector_scorecard.csv").fillna("").to_dict("records")
models = pd.read_csv(out / "forecast_model_summary.csv").fillna("").to_dict("records")
towers = pd.read_csv(out / "tower_scorecard.csv").fillna("").sort_values("risk_score", ascending=False).to_dict("records")
capacity = pd.read_csv(out / "capacity_outlook.csv").fillna("").to_dict("records")
maint = pd.read_csv(out / "maintenance_windows.csv").fillna("").to_dict("records")
val = json.loads((ROOT / "_daxValidation" / "results" / "summary.json").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- file manifest
manifest_dirs = {
    "data\\gold": ("data/gold", "*", "Gold CSV layer read by Power Query and the notebooks"),
    "_PythonNotebook": ("_PythonNotebook", "*.ipynb", "Executed analytics notebooks 01-08"),
    "_PythonNotebook\\notebooks_src": ("_PythonNotebook/notebooks_src", "*.py", "Notebook sources (jupytext percent format)"),
    "_PythonNotebook\\src": ("_PythonNotebook/src", "*.py", "Shared helpers (paths, palette, statistics)"),
    "_PythonNotebook\\data": ("_PythonNotebook/data", "*", "Clean parquet layer and data dictionary"),
    "_PythonNotebook\\outputs": ("_PythonNotebook/outputs", "*", "Consolidated outputs loaded into Power BI"),
    "_PythonNotebook\\images": ("_PythonNotebook/images", "*.png", "Exported figures (notebook-number prefix)"),
    "_daxValidation": ("_daxValidation", "*.*", "DAX validation scripts, engine and notebook"),
    "_daxValidation\\reference": ("_daxValidation/reference", "*", "DAX query outputs exported from Power BI"),
    "_daxValidation\\results": ("_daxValidation/results", "*", "Validation scorecards and logs"),
    "_staging": ("_staging", "*.py", "Report generator"),
    "Dashboard.SemanticModel\\definition": ("Dashboard.SemanticModel/definition", "**/*.tmdl", "Semantic model (TMDL)"),
    "Dashboard.Report\\definition\\pages": ("Dashboard.Report/definition/pages", "**/*.json", "Report pages and visuals (PBIR)"),
    "_doc": ("_doc", "*.*", "Plan and solution documents"),
    "_doc\\_build": ("_doc/_build", "*.*", "Document generators and extracted catalog"),
    "_brief": ("_brief", "*", "Approved report specification"),
}
manifest = []
for label, (rel, pattern, purpose) in manifest_dirs.items():
    files = [p for p in (ROOT / rel).glob(pattern) if p.is_file()]
    size = sum(p.stat().st_size for p in files)
    names = sorted(p.name for p in files) if len(files) <= 14 else []
    manifest.append({"folder": label, "files": len(files), "size_mb": round(size / 1e6, 2), "purpose": purpose, "names": names})
root_files = [p for p in ROOT.glob("*") if p.is_file() and not p.name.startswith(".")]
manifest.insert(0, {"folder": "(project root)", "files": len(root_files), "size_mb": round(sum(p.stat().st_size for p in root_files) / 1e6, 2),
                    "purpose": "PBIP entry point, R ETL, Quarto notebooks, Shiny app, brief", "names": sorted(p.name for p in root_files)})

data = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "pages": pages, "notebooks": notebooks,
        "outputs": outputs, "verdicts": verdicts, "detectors": detectors, "models": models, "towers": towers,
        "capacity": capacity, "maintenance": maint, "validation": val, "manifest": manifest,
        "report_images": sorted(p.name for p in (HERE / "report_images").glob("*.png"))}
(HERE / "doc_data.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")
missing = [(o["file"], c["name"]) for o in outputs for c in o["columns"] if not c["description"]]
print(f"{len(pages)} pages, {len(notebooks)} notebooks, {len(outputs)} output files, {len(manifest)} manifest rows")
print("undocumented output columns:", missing)
