"""Compare Power BI reference outputs with dax_engine results, cell by cell."""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import pandas as pd

import dax_engine as de

TOLERANCE = 1e-9  # absolute, scaled by max(1, |reference|)


def _parse_ref(v: str):
    if v == "" or v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return v


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def compare_cell(ref, py):
    """Return (status, abs_diff). status: pass | fail."""
    ref = _parse_ref(ref)
    if ref is None and de.blank(py):
        return "pass", 0.0
    if ref is None or de.blank(py):
        return "fail", None
    if isinstance(py, (dt.date, dt.datetime)):
        ok = py.strftime("%Y-%m-%dT%H:%M:%S") == ref
        return ("pass" if ok else "fail"), None
    if isinstance(py, str):
        return ("pass" if py == ref else "fail"), None
    r = _num(ref)
    if r is None:
        return "fail", None
    if math.isnan(r) or math.isnan(float(py)):
        return ("pass" if math.isnan(r) and math.isnan(float(py)) else "fail"), None
    diff = abs(float(py) - r)
    return ("pass" if diff <= TOLERANCE * max(1.0, abs(r)) else "fail"), diff


def reconcile(engine, grains, measures, ref_dir: Path):
    cells, outputs = [], {}
    names = [m["name"] for m in measures]
    folder = {m["name"]: m["displayFolder"] for m in measures}
    for g in grains:
        ref = pd.read_csv(ref_dir / f"{g['name']}.csv", dtype=str, keep_default_na=False)
        py = de.evaluate_grain(engine, g, names)
        outputs[g["name"]] = py
        keys = [c.replace("'", "") for c in g["groupBy"]]
        ref_keyed = {tuple(r[k] for k in keys): r for _, r in ref.iterrows()}
        py_keyed = {tuple(r[k] for k in keys): r for _, r in py.iterrows()}
        for k in sorted(set(ref_keyed) | set(py_keyed)):
            rr, pr = ref_keyed.get(k), py_keyed.get(k)
            for n in names:
                col = f"[{n}]"
                rv = None if rr is None else rr.get(col, "")
                pv = None if pr is None else pr.get(col)
                status, diff = compare_cell(rv, pv)
                cells.append({"grain": g["name"], "key": " | ".join(k), "measure": n, "folder": folder[n],
                              "reference": rv, "python": pv, "abs_diff": diff, "status": status,
                              "row_presence": "both" if rr is not None and pr is not None else ("reference only" if rr is not None else "python only")})
    return pd.DataFrame(cells), outputs


def scorecards(cells: pd.DataFrame):
    by_measure = (cells.groupby(["folder", "measure"])
                  .agg(cells_tested=("status", "size"), cells_passed=("status", lambda s: (s == "pass").sum()),
                       grains=("grain", "nunique"), max_abs_diff=("abs_diff", "max"))
                  .reset_index())
    by_measure["pass_rate"] = by_measure["cells_passed"] / by_measure["cells_tested"]
    by_measure["result"] = by_measure["pass_rate"].map(lambda r: "PASS" if r == 1 else "FAIL")
    by_grain = (cells.groupby("grain")
                .agg(cells_tested=("status", "size"), cells_passed=("status", lambda s: (s == "pass").sum()),
                     rows=("key", "nunique"))
                .reset_index())
    by_grain["pass_rate"] = by_grain["cells_passed"] / by_grain["cells_tested"]
    return by_measure, by_grain
