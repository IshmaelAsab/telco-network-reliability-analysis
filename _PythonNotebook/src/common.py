"""Shared helpers for the Phase 3 analytics notebooks: paths, data access, chart standards, statistics."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
NB = ROOT / "_PythonNotebook"
DATA = NB / "data"
IMAGES = NB / "images"
OUTPUTS = NB / "outputs"
GOLD = ROOT / "data" / "gold"
SILVER = ROOT / "data" / "silver"
DAXVAL = ROOT / "_daxValidation"
for p in (DATA, IMAGES, OUTPUTS):
    p.mkdir(exist_ok=True)
sys.path.insert(0, str(DAXVAL))  # dax_engine: validated Power Query rules and measure definitions

SEED = 42
RNG = np.random.default_rng(SEED)

# ---------------------------------------------------------------------------------------
# Chart standards (validated with the dataviz palette validator)
#   Towers: fixed categorical order - colour follows the tower, never its rank.
#   Focus charts: brand red for the subject / alerts, grey for context.
# ---------------------------------------------------------------------------------------
TOWER_ORDER = ["Los Angeles", "San Francisco", "San Diego", "San Jose", "Oakland", "Sacramento"]
# Validated palette assigned to towers in alphabetical order, matching Power BI legend order in the report
TOWER_COLOURS = dict(zip(sorted(TOWER_ORDER), ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]))
RED, GREY, LIGHT_GREY, INK, MUTED = "#E60000", "#4A4D4E", "#BEBEBE", "#25282B", "#6B6E70"
SURFACE = "#FFFFFF"

mpl.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 200, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "font.family": "Arial", "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.labelcolor": MUTED, "axes.edgecolor": LIGHT_GREY,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.grid.axis": "y",
    "grid.color": "#ECECEC", "grid.linewidth": 0.8, "xtick.color": MUTED, "ytick.color": MUTED,
    "lines.linewidth": 2.0, "legend.frameon": False, "legend.fontsize": 9, "text.color": INK,
    "axes.titlepad": 10,
})


def save_fig(fig, notebook: str, name: str):
    """Save to images/ with the notebook-number prefix, e.g. 02_drop_rate_by_tower.png."""
    path = IMAGES / f"{notebook}_{name}.png"
    fig.savefig(path, bbox_inches="tight", facecolor=SURFACE)
    return path


def label_line_ends(ax, series: dict, fmt="{:.1%}", dx=0.01):
    """Direct-label the last point of up to 4 lines (legend stays for identity)."""
    for name, (x, y, colour) in series.items():
        ax.annotate(f"{name} {fmt.format(y)}", (x, y), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=INK)


def date_axis(ax, fmt="%d %b", interval=7):
    ax.xaxis.set_major_locator(mpl.dates.DayLocator(interval=interval))
    ax.xaxis.set_major_formatter(mpl.dates.DateFormatter(fmt))


def pct_axis(ax, axis="y", decimals=0):
    fmt = mpl.ticker.PercentFormatter(1.0, decimals=decimals)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def thousands_axis(ax, axis="y"):
    f = mpl.ticker.FuncFormatter(lambda v, _: f"{v / 1e3:,.0f}K" if abs(v) >= 1e3 else f"{v:,.0f}")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(f)


# ---------------------------------------------------------------------------------------
# Data access
# ---------------------------------------------------------------------------------------
def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(DATA / f"{name}.parquet")


# ---------------------------------------------------------------------------------------
# Statistics helpers
# ---------------------------------------------------------------------------------------
def wilson(k, n, z=1.96):
    """Wilson score interval for a proportion (same formula as the DAX CI measures)."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    p = np.divide(k, n, out=np.zeros_like(k), where=n > 0)
    denom = 1 + z ** 2 / n
    centre = (p + z ** 2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / denom
    return centre - half, centre + half


def cramers_v(table: np.ndarray) -> float:
    chi2 = stats.chi2_contingency(table, correction=False)[0]
    n = table.sum()
    r, c = table.shape
    return math.sqrt(chi2 / (n * (min(r, c) - 1)))


def cohens_h(p1, p2) -> float:
    return 2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2))


def bh_adjust(pvals):
    """Benjamini-Hochberg false discovery rate adjustment."""
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    ranked = p[order] * len(p) / (np.arange(len(p)) + 1)
    adj = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty_like(adj)
    out[order] = np.minimum(adj, 1)
    return out


def fmt_p(p):
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


# ---------------------------------------------------------------------------------------
# Hypothesis verdicts (collected across notebooks into outputs/hypothesis_verdicts.csv)
# ---------------------------------------------------------------------------------------
VERDICTS = OUTPUTS / "hypothesis_verdicts.json"


def record_verdict(hid: str, hypothesis: str, verdict: str, evidence: str, caveat: str, notebook: str):
    assert verdict in ("Supported", "Partly Supported", "Rejected")
    data = json.loads(VERDICTS.read_text()) if VERDICTS.exists() else {}
    data[hid] = {"id": hid, "hypothesis": hypothesis, "verdict": verdict, "evidence": evidence,
                 "caveat": caveat, "notebook": notebook}
    VERDICTS.write_text(json.dumps(data, indent=2))
    pd.DataFrame(sorted(data.values(), key=lambda r: r["id"])).to_csv(OUTPUTS / "hypothesis_verdicts.csv", index=False)
    return pd.DataFrame([data[hid]])
