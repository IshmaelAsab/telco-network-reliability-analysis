"""Solution health check: confirms the model, report, notebooks, validation and documents agree.

Run from the project root (read-only; changes nothing):
    .venv/Scripts/python health_check.py

Each check prints PASS, WARN or FAIL with a one-line reason. Exit code 1 if anything fails.
"""
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "Dashboard.SemanticModel" / "definition"
REPORT = ROOT / "Dashboard.Report"
NB = ROOT / "_PythonNotebook"
VAL = ROOT / "_daxValidation"
DOC = ROOT / "_doc"
results = []


def check(name, status, detail):
    results.append((name, status, detail))


def mtime(p):
    return Path(p).stat().st_mtime


# ------------------------------------------------------------------ semantic model (saved TMDL)
sys.path.insert(0, str(DOC / "_build"))
cat_path = ROOT / "_doc" / "_build" / "health_model_catalog.json"
subprocess.run([sys.executable, str(DOC / "_build" / "extract_tmdl.py"), str(MODEL), str(cat_path)],
               check=True, capture_output=True)
cat = json.loads(cat_path.read_text(encoding="utf-8"))
cat_path.unlink()
doc_cat_path = DOC / "_build" / "model_catalog.json"
doc_cat = json.loads(doc_cat_path.read_text(encoding="utf-8")) if doc_cat_path.exists() else {}
docs_match_model = all(doc_cat.get(k) == cat[k] for k in ("tables", "columns", "measures", "relationships", "expressions"))
nt, nc, nm, nr = len(cat["tables"]), len(cat["columns"]), len(cat["measures"]), len(cat["relationships"])
check("Model objects", "PASS" if nm and nr else "FAIL", f"{nt} tables, {nc} columns, {nm} measures, {nr} relationships")
undoc = [m["name"] for m in cat["measures"] if not m["description"]] + [f"{c['table']}[{c['name']}]" for c in cat["columns"] if not c["description"]]
check("Descriptions", "PASS" if not undoc else "WARN", "every measure and column described" if not undoc else f"missing: {undoc[:5]}")
nofolder = [m["name"] for m in cat["measures"] if not m["displayFolder"]]
check("Display folders", "PASS" if not nofolder else "WARN", "every measure in a folder" if not nofolder else f"no folder: {nofolder[:5]}")
paths = [t["name"] for t in cat["tables"] if re.search(r'File\.Contents\("', t["source"])]
check("Source paths", "PASS" if not paths else "FAIL", "all file paths use the folder parameters" if not paths else f"hard-coded: {paths}")

# ------------------------------------------------------------------ DAX validation is current for these measures
summary = json.loads((VAL / "results" / "summary.json").read_text(encoding="utf-8"))
full = summary["measures_passing"] == summary["measures"] and summary["cells_passed"] == summary["cells_tested"]
check("DAX validation result", "PASS" if full else "FAIL",
      f"{summary['measures_passing']}/{summary['measures']} measures, {summary['cells_passed']:,}/{summary['cells_tested']:,} cells (run {summary['run_at']})")
validated = {(m["name"], m["expression"]) for m in json.loads((VAL / "measures_catalog.json").read_text(encoding="utf-8"))}
current = {(m["name"], m["expression"]) for m in cat["measures"]}
changed = sorted({n for n, _ in current ^ validated})
check("Validation covers current DAX", "PASS" if not changed else "FAIL",
      "saved measures match the validated set" if not changed else f"re-validate; changed or new: {changed[:6]}")

# ------------------------------------------------------------------ report (PBIR)
pages = list((REPORT / "definition" / "pages").glob("*/page.json"))
names = [json.loads(p.read_text(encoding="utf-8"))["displayName"] for p in pages]
visuals = len(list((REPORT / "definition" / "pages").glob("*/visuals/*/visual.json")))
check("Report pages", "PASS" if len(pages) == 10 and "Page 1" not in names else "WARN", f"{len(pages)} pages, {visuals} visuals")
cli = shutil.which("powerbi-report-author")
if cli:
    r = subprocess.run([cli, "validate", str(REPORT)], capture_output=True, text=True, shell=sys.platform == "win32")
    try:
        d = json.loads(r.stdout).get("data", {})
        diag = d.get("diagnostics") or {}
        only_unreachable = set(diag) <= {"PBIR_SCHEMA_UNREACHABLE"}
        status = "PASS" if d.get("result") == "succeeded" else ("WARN" if d.get("errorCount") == 0 and only_unreachable else "FAIL")
        note = "; some schema versions could not be downloaded (offline), those files were not schema-checked" if diag and only_unreachable else ""
        check("Report schema validation", status, f"{d.get('errorCount')} errors, {d.get('warningCount')} warnings{note}")
    except json.JSONDecodeError:
        check("Report schema validation", "WARN", "could not read validator output")
else:
    check("Report schema validation", "WARN", "powerbi-report-author CLI not on PATH; skipped")
theme = list((REPORT / "StaticResources" / "RegisteredResources").glob("CorporateRed-*.json"))
check("Report theme", "PASS" if len(theme) == 1 else "WARN", theme[0].name if theme else "theme file missing")

# ------------------------------------------------------------------ notebooks and outputs
bad, unrun = [], []
for ipynb in sorted(NB.glob("0*.ipynb")):
    nbj = json.loads(ipynb.read_text(encoding="utf-8"))
    code = [c for c in nbj["cells"] if c["cell_type"] == "code"]
    if any(o.get("output_type") == "error" for c in code for o in c.get("outputs", [])):
        bad.append(ipynb.stem)
    if any(c.get("execution_count") is None for c in code if "".join(c["source"]).strip()):
        unrun.append(ipynb.stem)
    src = NB / "notebooks_src" / (ipynb.stem + ".py")
    if src.exists() and mtime(src) > mtime(ipynb):
        unrun.append(ipynb.stem + " (source newer)")
check("Notebooks executed", "PASS" if not bad and not unrun else "FAIL",
      f"{len(list(NB.glob('0*.ipynb')))} notebooks, no errors" if not bad and not unrun else f"errors: {bad}; not run: {unrun}")
outputs = sorted((NB / "outputs").glob("*.csv"))
empty = [o.name for o in outputs if o.stat().st_size < 50]
check("Python outputs", "PASS" if len(outputs) >= 9 and not empty else "FAIL", f"{len(outputs)} CSV files" + (f"; empty: {empty}" if empty else ""))
oldest_out = min(mtime(o) for o in outputs)
newest_nb = max(mtime(p) for p in NB.glob("0*.ipynb"))
check("Outputs match notebooks", "PASS" if oldest_out >= newest_nb - 3600 * 24 else "WARN",
      "outputs written by the latest notebook runs" if oldest_out >= newest_nb - 3600 * 24 else "some outputs are older than the notebooks; re-run")

# ------------------------------------------------------------------ data
gold = ROOT / "data" / "gold"
need = ["cdr_stream_minute_gold.csv", "cdr_stream_hour_gold.csv", "cdr_stream_day_gold.csv", "cdr_hour_forecast.csv",
        "cdr_status_type_hour_gold.csv", "pcmd_stream_hour_gold.csv", "incident_log.csv"]
missing = [f for f in need if not (gold / f).exists()]
check("Gold files", "PASS" if not missing else "FAIL", f"{len(need) - len(missing)}/{len(need)} present" + (f"; missing {missing}" if missing else ""))

# ------------------------------------------------------------------ documents
for stem in ("Network_Reliability_Solution_Documentation", "Network_Reliability_Solution_Plan", "Network_Reliability_Decision_Science_Report"):
    docx, pdf = DOC / f"{stem}.docx", DOC / f"{stem}.pdf"
    if not docx.exists() or not pdf.exists():
        check(f"Document {stem}", "FAIL", "docx or pdf missing")
        continue
    stale = mtime(pdf) < mtime(docx) - 5
    behind = not docs_match_model or mtime(docx) < mtime(doc_cat_path) - 5
    status = "PASS" if not stale and not behind else "WARN"
    detail = f"docx + pdf, built {datetime.fromtimestamp(mtime(docx)):%d %b %Y %H:%M}"
    if stale:
        detail += "; PDF older than docx (run finalise_docs.ps1)"
    if behind:
        detail += "; the saved model differs from the one documented (rebuild docs)"
    check(f"Document {stem.replace('Network_Reliability_', '').replace('_', ' ')}", status, detail)

# ------------------------------------------------------------------ version control hygiene
ignore = (ROOT / ".gitignore").read_text(encoding="utf-8") if (ROOT / ".gitignore").exists() else ""
raw_ignored = all(re.search(rf"^/?data/{d}/", ignore, re.M) for d in ("bronze", "silver"))
too_big = [str(p.relative_to(ROOT)) for p in (ROOT / "data" / "gold").glob("*") if p.stat().st_size > 95e6]
check("Git: large data", "PASS" if raw_ignored and not too_big else "WARN",
      ("raw data (bronze, silver) ignored" if raw_ignored else "data/bronze or data/silver not in .gitignore")
      + ("; gold files under GitHub's 100 MB limit" if not too_big else f"; too large for GitHub: {too_big}"))

# ------------------------------------------------------------------ report
w = max(len(n) for n, _, _ in results)
for name, status, detail in results:
    print(f"{status:<5} {name:<{w}}  {detail}")
fails = sum(s == "FAIL" for _, s, _ in results)
warns = sum(s == "WARN" for _, s, _ in results)
print(f"\n{len(results)} checks: {len(results) - fails - warns} pass, {warns} warn, {fails} fail")
sys.exit(1 if fails else 0)
