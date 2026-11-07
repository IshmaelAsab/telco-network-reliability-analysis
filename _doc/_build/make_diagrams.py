"""Draw the architecture and schema diagrams for the solution documentation.

The schema diagram is drawn from model_catalog.json (extracted from the saved TMDL),
so it always matches the model on disk.
Usage (from the project root): .venv/Scripts/python _doc/_build/make_diagrams.py
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
OUT = HERE / "diagrams"
OUT.mkdir(exist_ok=True)
CAT = json.loads((HERE / "model_catalog.json").read_text(encoding="utf-8"))

RED, DARK, INK, LIGHT, MID, WHITE = "#E60000", "#4A4D4E", "#25282B", "#F2F2F2", "#BEBEBE", "#FFFFFF"
PY = "#2a78d6"  # Python-sourced tables (validated categorical blue)
plt.rcParams.update({"font.family": "Arial", "font.size": 10})


def box(ax, x, y, w, h, title, lines=(), fill=WHITE, edge=DARK, title_color=INK, lw=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fill, ec=edge, lw=lw))
    ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="top", fontsize=10.5, fontweight="bold", color=title_color)
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.62 - i * 0.32, t, ha="center", va="top", fontsize=8.5, color=DARK)


def arrow(ax, x1, y1, x2, y2, text=None, color=DARK):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", color=color, lw=1.4, shrinkA=2, shrinkB=2))
    if text:
        if abs(x1 - x2) < 0.01:  # vertical: label to the right of the shaft
            ax.text(x1 + 0.15, (y1 + y2) / 2, text, ha="left", va="center", fontsize=8, color=DARK)
        else:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, text, ha="center", va="bottom", fontsize=8, color=DARK)


# ------------------------------------------------------------------ architecture / lineage
fig, ax = plt.subplots(figsize=(13, 6.2))
ax.set_xlim(0, 20)
ax.set_ylim(0, 9.4)
ax.axis("off")
box(ax, 0.2, 5.6, 3.2, 2.6, "R ETL (v3)", ["telco_etl_offline.R", "simulate + clean", "bronze > silver > gold"])
box(ax, 4.3, 5.6, 3.4, 2.6, "Gold CSV layer", ["data\\gold\\", "minute / hour / day", "status x type, PCMD, incidents"])
box(ax, 8.6, 5.6, 3.6, 2.6, "Power Query", ["Gold Folder and", "Python Outputs Folder", "parameters; sort keys in PQ"])
box(ax, 13.1, 5.6, 3.3, 2.6, "Semantic model", ["Dashboard.SemanticModel", f"{len(CAT['tables'])} tables, {len(CAT['measures'])} measures",
                                                 f"{len(CAT['relationships'])} relationships (TMDL)"], edge=RED, title_color=RED, lw=2)
box(ax, 17.2, 5.6, 2.6, 2.6, "Report", ["Dashboard.Report", "10 PBIR pages", "build_report.py"], edge=RED, title_color=RED, lw=2)
box(ax, 4.3, 1.0, 3.4, 2.8, "Python notebooks", ["01-08 (_PythonNotebook)", "parquet layer, tests,", "forecasts, detectors"], edge=PY, title_color=PY)
box(ax, 8.6, 1.0, 3.6, 2.8, "Python outputs", ["outputs\\*.csv", "scorecard, anomaly log,", "ETS forecast, verdicts"], edge=PY, title_color=PY)
box(ax, 13.1, 1.0, 3.3, 2.8, "DAX validation", ["00_dax_validation.ipynb", "dax_engine.py re-computes", "every measure (1e-9)"], fill=LIGHT)
box(ax, 0.2, 1.0, 3.2, 2.8, "Prophet forecast", ["02_Forecasting_with_", "Prophet.qmd (R)", "reference forecast"])
arrow(ax, 3.4, 6.9, 4.3, 6.9)
arrow(ax, 7.7, 6.9, 8.6, 6.9)
arrow(ax, 12.2, 6.9, 13.1, 6.9, "import")
arrow(ax, 16.4, 6.9, 17.2, 6.9)
arrow(ax, 6.0, 5.6, 6.0, 3.8, "read gold")
arrow(ax, 7.7, 2.4, 8.6, 2.4)
arrow(ax, 10.4, 3.8, 10.4, 5.6, "load")
arrow(ax, 3.4, 3.4, 4.9, 5.6)
ax.text(2.2, 4.75, "reads gold, writes\nforecast CSV to gold", fontsize=8, color=DARK, ha="center")
arrow(ax, 14.75, 5.6, 14.75, 3.8, "DAX query export")
arrow(ax, 12.2, 1.4, 13.1, 1.4, color=MID)
ax.text(12.65, 1.55, "same\ninputs", ha="center", va="bottom", fontsize=8, color=DARK)
ax.text(10, 9.1, "Solution architecture and data lineage", ha="center", fontsize=14, fontweight="bold", color=INK)
ax.text(10, 8.6, "Red: Power BI deliverables   Blue: Python analytics   Grey: validation", ha="center", fontsize=9, color=DARK)
fig.savefig(OUT / "architecture.png", dpi=200, bbox_inches="tight", facecolor=WHITE)
plt.close(fig)

# ------------------------------------------------------------------ star schema (from TMDL)
def clean(ref):
    t, c = ref.split(".", 1) if not ref.startswith("'") else ref[1:].split("'.", 1)
    return t.strip("'"), c.strip("'")


rels = [(clean(r["fromColumn"]), clean(r["toColumn"]), r.get("crossFilteringBehavior") == "bothDirections") for r in CAT["relationships"]]
dims = {"Date": (3.0, 5.0), "Tower": (10.0, 5.0), "Time": (17.0, 5.0)}
facts = sorted({f[0] for f, _, _ in rels} - set(dims))
python_tables = {"Tower Scorecard", "Anomaly Log", "ETS Forecast Hourly", "Maintenance Windows"}
row1 = [f for f in facts if f not in python_tables]
row2 = [f for f in facts if f in python_tables]
pos = {}
for row, y in ((row1, 9.0), (row2, 1.0)):
    n = len(row)
    for i, t in enumerate(row):
        pos[t] = (1.2 + i * (17.6 / max(n - 1, 1)) if n > 1 else 10.0, y)
pos.update(dims)
W_, H_ = 2.7, 1.25
fig, ax = plt.subplots(figsize=(14, 8.2))
ax.set_xlim(-0.6, 20.6)
ax.set_ylim(-0.4, 11.4)
ax.axis("off")
for (ft, fc), (tt, tc), both in rels:
    (x1, y1), (x2, y2) = pos[ft], pos[tt]
    col = PY if ft in python_tables else MID
    sy1, sy2 = (y1 - H_ / 2, y2 + H_ / 2) if y1 > y2 else (y1 + H_ / 2, y2 - H_ / 2)
    ax.plot([x1, x2], [sy1, sy2], color=RED if both else col, lw=2.2 if both else 1.0, alpha=0.9, zorder=1)
    if both:
        ax.text((x1 + x2) / 2 + 0.25, (y1 + y2) / 2, "1:1, both directions", fontsize=8.5, color=RED)
for t, (x, y) in pos.items():
    is_dim = t in dims
    edge = RED if is_dim else (PY if t in python_tables else DARK)
    ax.add_patch(FancyBboxPatch((x - W_ / 2, y - H_ / 2), W_, H_, boxstyle="round,pad=0.02,rounding_size=0.1",
                                fc=WHITE, ec=edge, lw=2 if is_dim else 1.2, zorder=2))
    ncols = next(tb["columnCount"] for tb in CAT["tables"] if tb["name"] == t)
    ax.text(x, y + 0.15, t, ha="center", va="center", fontsize=9.5, fontweight="bold", color=edge if is_dim else INK, zorder=3)
    role = "dimension" if is_dim else ("reference" if t == "Incident Log" else "fact")
    ax.text(x, y - 0.28, role + f" | {ncols} cols", ha="center", va="center", fontsize=8, color=DARK, zorder=3)
others = [tb["name"] for tb in CAT["tables"] if tb["name"] not in pos]
ax.text(10, 11.1, "Semantic model: star schema (drawn from the saved TMDL)", ha="center", fontsize=14, fontweight="bold", color=INK)
ax.text(10, 10.6, "Red: shared dimensions   Grey: gold facts   Blue: Python Analytics tables   All other relationships are many-to-one, single direction",
        ha="center", fontsize=9, color=DARK)
ax.text(10, -0.25, "Disconnected tables: " + ", ".join(others), ha="center", fontsize=8.5, color=DARK, wrap=True)
fig.savefig(OUT / "star_schema.png", dpi=200, bbox_inches="tight", facecolor=WHITE)
plt.close(fig)
print("wrote", sorted(p.name for p in OUT.glob("*.png")))
