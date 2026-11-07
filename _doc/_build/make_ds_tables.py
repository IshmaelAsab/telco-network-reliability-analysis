"""Readable data for the report's wide table visuals, from Power BI's own exported values.

Wide tables shrink too far when a page screenshot is fitted to A4, so the walkthrough shows the
screenshot plus the same values as a document table. Sources: _daxValidation/reference/g02_tower.csv
(Power BI values per tower, all dates) and the Python outputs the model loads.
Usage (project root): .venv/Scripts/python _doc/_build/make_ds_tables.py
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
REF = ROOT / "_daxValidation" / "reference"
OUT = ROOT / "_PythonNotebook" / "outputs"
t = pd.read_csv(REF / "g02_tower.csv").rename(columns=lambda c: c.split("[")[-1].rstrip("]"))
pct = lambda v, d=1: f"{100 * v:.{d}f}%"
sign = lambda v, d=0: f"{v:+.{d}f}"
tables = {}

r = t.sort_values("Tower Risk Score", ascending=False)
tables["Which towers need action, and what action?"] = {
    "columns": ["Tower", "Risk score", "Tier", "Drop rate", "vs network (bps)", "Alert hours", "Capacity used", "Recommended actions"],
    "widths": [1150, 750, 800, 800, 900, 800, 900, 3538],
    "rows": [[x[0], f"{x[1]:.0f}", x[2], pct(x[3], 2), sign(x[4]), str(int(x[5])), pct(x[6]), x[7]] for x in
             r[["Tower", "Tower Risk Score", "Tower Risk Tier", "Drop Rate", "Drop Rate vs Network (bps)", "Anomaly Hours", "Capacity Utilisation %", "Recommended Actions"]].itertuples(index=False)]}

r = t.sort_values("Drop Rate", ascending=False)
tables["Which tower differences are statistically real?"] = {
    "columns": ["Tower", "Drop rate", "95% CI lower", "95% CI upper", "vs network (bps)", "Z-score", "Outside control limits"],
    "widths": [1600, 1150, 1250, 1250, 1400, 1150, 1838],
    "rows": [[x.Tower, pct(x[1], 2), pct(x[2], 2), pct(x[3], 2), sign(x[4]), f"{x[5]:.2f}", "Yes" if x[6] == 1 else "No"] for x in
             r[["Tower", "Drop Rate", "Drop Rate CI Lower", "Drop Rate CI Upper", "Drop Rate vs Network (bps)", "Drop Rate Z-Score", "Out of Control Flag"]].itertuples(index=False)]}

r = t.sort_values("Total Records", ascending=False)
tables["How do towers rank on volume, reliability and risk?"] = {
    "columns": ["Tower", "Total records", "Traffic share", "Drop rate", "Drop-rate rank", "Load-adjusted gap", "Risk score", "Tier"],
    "widths": [1500, 1250, 1150, 1050, 1100, 1350, 1100, 1138],
    "rows": [[x.Tower, f"{int(x[1]):,}", pct(x[2]), pct(x[3], 2), str(int(x[4])), f"{100 * x[5]:+.1f}%", f"{x[6]:.0f}", x[7]] for x in
             r[["Tower", "Total Records", "Tower Traffic Share", "Drop Rate", "Tower Drop Rate Rank", "Load-Adjusted Reliability Gap", "Tower Risk Score", "Tower Risk Tier"]].itertuples(index=False)]}

al = pd.read_csv(OUT / "anomaly_log.csv", parse_dates=["Timestamp"])
al = al[al.Consensus].sort_values(["severity", "Timestamp"], key=lambda s: s.map({"High": 0, "Medium": 1}) if s.name == "severity" else s)
tables["Which tower-hours need investigation, and which detectors fired?"] = {
    "columns": ["Date and hour", "Tower", "Severity", "Detectors", "Incident (ground truth)"],
    "widths": [1700, 1400, 1100, 3738, 1700],
    "rows": [[f"{x.Timestamp:%d %b %H:00}", x.Tower, x.severity, x.detectors, x.incident_id_ground_truth if isinstance(x.incident_id_ground_truth, str) else "—"]
             for x in al.head(12).itertuples()],
    "note": f"First 12 of {len(al)} consensus tower-hours, High severity first (the report table lists all of them and sorts by date)."}

hv = pd.read_csv(OUT / "hypothesis_verdicts.csv")
tables["What did each hypothesis test find?"] = {
    "columns": ["ID", "Hypothesis", "Verdict", "Evidence"],
    "widths": [600, 2900, 1300, 4838],
    "rows": hv[["id", "hypothesis", "verdict", "evidence"]].values.tolist()}

dsc = pd.read_csv(OUT / "detector_scorecard.csv")
inc_cols = [c for c in dsc.columns if c.startswith("INC-")]
tables["How did each detector score against the incident log?"] = {
    "columns": ["Detector", "Precision", "False flags / week", *[c.split(" (")[0] + " " + c.split("(")[1].rstrip(")") for c in inc_cols]],
    "widths": [1900, 1000, 1100, *[int(5638 / len(inc_cols))] * len(inc_cols)],
    "rows": [[d, pct(pr), f"{ff:.1f}", *map(str, rest)] for d, pr, ff, *rest in
             dsc[["detector", "precision", "false_flags_per_week", *inc_cols]].values.tolist()],
    "note": "Hours from the start of each incident to the detector's first flag; 'missed' means it never fired during the incident."}

(HERE / "ds_tables.json").write_text(json.dumps(tables, indent=1, default=str), encoding="utf-8")
print(len(tables), "tables:", list(tables))
