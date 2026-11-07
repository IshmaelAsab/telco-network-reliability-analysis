# %% [markdown]
# # 08 — Capacity, Risk Scoring and Prescriptive Actions
#
# ## Introduction & Hypotheses
# Notebooks 02–07 explain reliability, forecast demand and detect incidents. This notebook turns those results into decisions: which towers are at risk, where capacity is short, and when maintenance can be done with the least customer impact. It tests no new hypothesis; it consolidates the evidence.
#
# ## Review
# - Capacity is planned for the **busy hour**, using a robust statistic rather than the single highest hour, which may be an incident (ITU-T E.500 busy-hour practice).
# - A **composite risk score** is useful only if its parts and weights are transparent and its ranking is stable under reasonable alternative weights (OECD/JRC *Handbook on Constructing Composite Indicators*, 2008).
# - Planned work should go in the hours with the lowest forecast traffic, using the forecast's upper bound to stay conservative.
#
# ## Methodology
# 1. **Capacity baseline:** compare each tower's observed maximum hour with its 99th-percentile hour excluding incidents (Phase 1 open point). Assumed capacity = 1.25 × baseline (decision Q4).
# 2. **Capacity outlook:** calibrated upper-bound forecast busy hour (notebook 05) ÷ capacity, and the drop rate expected at that load (notebook 03 load curve). Status: at risk ≥ 100%, watch ≥ 90%. Capacity itself is an assumption (1.25 × baseline), not engineering data.
# 3. **Risk score (0–100)** from five normalised components: load-adjusted reliability gap (30%), recent drop-rate trend (20%), recent consensus anomalies (20%), forecast capacity utilisation (20%), recent signalling latency (10%). Recent = 13–26 May vs 29 Apr–12 May. Tiers: High ≥ 60, Medium 35–59, Low < 35. Rank stability is checked with equal weights and leave-one-component-out weights.
# 4. **Maintenance windows:** per tower, the two lowest-traffic 3-hour windows in the next 7 days (upper bound).
# 5. Export consolidated datasets for Power BI (Phase 4).

# %%
import sys, json, warnings
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from src.common import *
warnings.filterwarnings("ignore")

NB_ID = "08"
hourly = load("network_hourly")
signalling = load("signalling_hourly")
incidents = load("incidents")
scores = load("06_detector_scores")
fc = pd.read_csv(OUTPUTS / "python_forecast_hourly.csv", parse_dates=["Timestamp"])
CAP_MULT = 1.25
RECENT = (pd.Timestamp("2023-05-13"), pd.Timestamp("2023-05-26 23:00"))
PRIOR = (pd.Timestamp("2023-04-29"), pd.Timestamp("2023-05-12 23:00"))

h = hourly.copy()
h["in_incident"] = False
for _, inc in incidents.iterrows():
    h.loc[(h.Tower == inc.Tower) & (h.Timestamp >= inc.Start.floor("h")) & (h.Timestamp <= inc.End), "in_incident"] = True

# %% [markdown]
# ## Analysis
# ### 1. Capacity baseline: maximum hour vs clean 99th percentile

# %%
base = pd.DataFrame({
    "max_hour": h.groupby("Tower").Records.max(),
    "p99_clean": h[~h.in_incident].groupby("Tower").Records.quantile(0.99),
})
base["max_vs_p99"] = base.max_hour / base.p99_clean - 1
base["capacity_max_based"] = CAP_MULT * base.max_hour
base["capacity_p99_based"] = CAP_MULT * base.p99_clean
base = base.reindex(TOWER_ORDER)
base.round(3)

# %% [markdown]
# ### 2. Capacity outlook for 27 May – 2 June

# %%
busy = fc.groupby("Tower").agg(forecast_busy_hour=("Upper", "max"), forecast_point_busy=("Forecast", "max"),
                               forecast_7d=("Forecast", "sum"))
cap = base.join(busy)
cap["util_max_based"] = cap.forecast_busy_hour / cap.capacity_max_based
cap["util_p99_based"] = cap.forecast_busy_hour / cap.capacity_p99_based
cap["headroom_p99_based"] = 1 - cap.util_p99_based

# Expected drop rate at the forecast busy hour, from each tower's load curve (notebook 03 method)
h["load"] = h.Records / h.Tower.map(base.p99_clean)
curve = h[~h.in_incident].assign(bin=lambda d: (d.load * 20).round() / 20).groupby(["Tower", "bin"]).agg(d=("Dropped", "sum"), n=("Records", "sum"))
curve["rate"] = curve.d / curve.n
def expected_drop(tower, load):
    c = curve.loc[tower]
    c = c[c.n >= 500]
    return float(np.interp(load, c.index.to_numpy(), c.rate.to_numpy()))
cap["busy_hour_load"] = cap.forecast_busy_hour / cap.p99_clean
cap["expected_busy_hour_drop_rate"] = [expected_drop(t, l) for t, l in cap.busy_hour_load.items()]
cap["util_point_p99_based"] = cap.forecast_point_busy / cap.capacity_p99_based
# Status uses the calibrated upper bound (conservative): at risk if the busy hour could exceed assumed capacity
cap["status"] = np.select([cap.util_p99_based >= 1, cap.util_p99_based >= 0.9], ["At risk (upper bound >= 100%)", "Watch (upper bound >= 90%)"], "OK")
cap[["forecast_7d", "forecast_point_busy", "forecast_busy_hour", "capacity_p99_based", "util_point_p99_based", "util_p99_based", "util_max_based", "expected_busy_hour_drop_rate", "status"]].round(3)

# %%
c = cap.sort_values("util_p99_based")
fig, ax = plt.subplots(figsize=(8.5, 3.6))
y = np.arange(len(c))
ax.barh(y, c.util_p99_based, color=[RED if v >= 0.9 else LIGHT_GREY for v in c.util_p99_based], height=0.6)
ax.scatter(c.util_max_based, y, marker="|", s=250, color=INK, zorder=3)
for yi, v in zip(y, c.util_p99_based):
    ax.annotate(f"{v:.1%}", (v, yi), xytext=(5, 0), textcoords="offset points", va="center", fontsize=9)
ax.axvline(0.9, color=MUTED, lw=1, ls="--")
ax.set_ylim(-1.1, len(c) - 0.4)
ax.annotate("90% watch line", (0.9, -0.85), xytext=(4, 0), textcoords="offset points", fontsize=8.5, color=MUTED, va="center")
ax.set_yticks(y, c.index)
ax.set_xlim(0, 1.15)
pct_axis(ax, "x")
ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
ax.set_title("Forecast busy-hour utilisation (upper bound), next 7 days\nbars: clean p99 capacity baseline; ticks: max-hour baseline", fontsize=11)
save_fig(fig, NB_ID, "capacity_utilisation_outlook")
plt.show()

# %% [markdown]
# ### 3. Tower risk score

# %%
def window(df, a, b, col="Timestamp"):
    return df[(df[col] >= a) & (df[col] <= b)]

rec, pri = window(h, *RECENT), window(h, *PRIOR)
net = h.Dropped.sum() / h.Records.sum()
comp = pd.DataFrame(index=TOWER_ORDER)
# Load-adjusted reliability gap: actual drops vs drops expected at the network's load curve (incident hours excluded)
net_curve = h[~h.in_incident].assign(bin=lambda d: (d.load * 20).round() / 20).groupby("bin").agg(d=("Dropped", "sum"), n=("Records", "sum"))
net_curve["rate"] = net_curve.d / net_curve.n
h["expected_drops"] = h.Records * np.interp(h.load, net_curve.index, net_curve.rate)
clean = h[~h.in_incident].groupby("Tower").agg(d=("Dropped", "sum"), e=("expected_drops", "sum"))
comp["reliability_gap"] = clean.d / clean.e - 1
comp["drop_trend_pp"] = (rec.groupby("Tower").Dropped.sum() / rec.groupby("Tower").Records.sum()
                         - pri.groupby("Tower").Dropped.sum() / pri.groupby("Tower").Records.sum()) * 100
comp["anomalies_per_week"] = window(scores, *RECENT).groupby("Tower").Consensus.sum() / 2
comp["capacity_utilisation"] = cap.util_p99_based
s_rec = window(signalling, *RECENT)
comp["signalling_ms"] = s_rec.groupby("Tower")["Total Duration ms"].sum() / s_rec.groupby("Tower").Procedures.sum()
comp = comp.fillna(0)

WEIGHTS = {"reliability_gap": 0.30, "drop_trend_pp": 0.20, "anomalies_per_week": 0.20, "capacity_utilisation": 0.20, "signalling_ms": 0.10}
norm = (comp - comp.min()) / (comp.max() - comp.min()).replace(0, 1)

def score_with(weights):
    w = pd.Series(weights) / sum(weights.values())
    return (norm[w.index] * w).sum(axis=1) * 100

comp["risk_score"] = score_with(WEIGHTS)
comp["risk_tier"] = np.select([comp.risk_score >= 60, comp.risk_score >= 35], ["High", "Medium"], "Low")
comp["rank"] = comp.risk_score.rank(ascending=False).astype(int)
comp.sort_values("rank").round(3)

# %%
sens = pd.DataFrame({"base": comp["rank"]})
sens["equal_weights"] = score_with({k: 1 for k in WEIGHTS}).rank(ascending=False).astype(int)
for k in WEIGHTS:
    sens[f"without_{k}"] = score_with({kk: v for kk, v in WEIGHTS.items() if kk != k}).rank(ascending=False).astype(int)
sens["rank_range"] = sens.max(axis=1) - sens.min(axis=1)
top = comp["rank"].idxmin()
top_stable = (sens.loc[top] <= 2).all()
print(f"Highest-risk tower {top}: stays in the top 2 under every weighting = {top_stable}")
sens.sort_values("base")

# %%
c = comp.sort_values("risk_score")
contrib = norm.loc[c.index, list(WEIGHTS)] * pd.Series(WEIGHTS) * 100
labels = {"reliability_gap": "Reliability gap", "drop_trend_pp": "Drop trend", "anomalies_per_week": "Anomalies",
          "capacity_utilisation": "Capacity", "signalling_ms": "Signalling"}
shades = ["#E60000", "#F06666", "#4A4D4E", "#8C8F90", "#BEBEBE"]
fig, ax = plt.subplots(figsize=(9, 3.8))
left = np.zeros(len(c))
for (k, col), shade in zip(contrib.items(), shades):
    ax.barh(c.index, col, left=left, color=shade, height=0.6, label=labels[k], edgecolor=SURFACE, linewidth=1.5)
    left += col.to_numpy()
for i, (t, v) in enumerate(c.risk_score.items()):
    ax.annotate(f"{v:.0f}  {c.loc[t,'risk_tier']}", (v, i), xytext=(5, 0), textcoords="offset points", va="center", fontsize=9,
                bbox=dict(boxstyle="square,pad=0.15", fc=SURFACE, ec="none"), zorder=4)
ax.axvline(60, color=MUTED, lw=1, ls="--"); ax.axvline(35, color=MUTED, lw=1, ls=":")
ax.set_xlim(0, 110)
ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
ax.legend(ncol=5, loc="lower center", bbox_to_anchor=(0.5, -0.32))
ax.set_title("Tower risk score (0–100) and what drives it; dashed = High tier (60), dotted = Medium (35)")
save_fig(fig, NB_ID, "tower_risk_score")
plt.show()

# %% [markdown]
# ### 4. Maintenance windows

# %%
mw = []
for t in TOWER_ORDER:
    f = fc[fc.Tower == t].set_index("Timestamp").Upper
    roll = f.rolling(3).sum().dropna()
    picked = []
    for end, v in roll.sort_values().items():
        start = end - pd.Timedelta(hours=2)
        if all(abs((start - p).total_seconds()) >= 6 * 3600 for p, _ in picked):
            picked.append((start, v))
        if len(picked) == 2:
            break
    for rank, (start, v) in enumerate(picked, start=1):
        mw.append({"Tower": t, "Rank": rank, "Window Start": start, "Window End": start + pd.Timedelta(hours=3),
                   "Expected Records (upper bound)": round(v, 0), "Share of Tower Busy Hour": v / 3 / cap.loc[t, "forecast_busy_hour"]})
mw = pd.DataFrame(mw).merge(load("towers")[["Tower", "Tower ID"]], on="Tower")
mw.to_csv(OUTPUTS / "maintenance_windows.csv", index=False)
mw.round(3)

# %% [markdown]
# ### 5. Prescriptive playbook and consolidated exports

# %%
def actions(t):
    r, a = comp.loc[t], []
    if r.reliability_gap > 0.15:
        a.append("Field engineering review: drop rate above load-adjusted expectation")
    if r.drop_trend_pp > 0.5:
        a.append("Investigate recent drop-rate rise (check CUSUM alarms)")
    if cap.loc[t, "util_p99_based"] >= 0.9:
        a.append("Capacity relief before forecast busy hour")
    if r.anomalies_per_week >= 3:
        a.append("Review consensus anomaly log with NOC")
    if r.signalling_ms > comp.signalling_ms.median() * 1.1:
        a.append("Core-network check: signalling latency above peers")
    return "; ".join(a) or "Routine monitoring"

scorecard = comp.join(cap[["forecast_7d", "forecast_busy_hour", "p99_clean", "capacity_p99_based", "util_p99_based", "expected_busy_hour_drop_rate", "status"]])
scorecard["recommended_actions"] = [actions(t) for t in scorecard.index]
scorecard = scorecard.join(mw[mw.Rank == 1].set_index("Tower")[["Window Start", "Window End"]].rename(columns={"Window Start": "next_maintenance_start", "Window End": "next_maintenance_end"}))
towers = load("towers").set_index("Tower")
scorecard.insert(0, "Tower ID", towers.loc[scorecard.index, "Tower ID"])
scorecard.index.name = "Tower"
scorecard.round(4).to_csv(OUTPUTS / "tower_scorecard.csv")
cap.round(4).to_csv(OUTPUTS / "capacity_outlook.csv")
scorecard[["risk_score", "risk_tier", "status", "recommended_actions"]].sort_values("risk_score", ascending=False).round(1)

# %%
verdicts = pd.read_csv(OUTPUTS / "hypothesis_verdicts.csv")
manifest = pd.DataFrame([(f.name, len(pd.read_csv(f))) for f in sorted(OUTPUTS.glob("*.csv"))], columns=["file", "rows"])
display(verdicts[["id", "verdict", "notebook"]])
manifest

# %% [markdown]
# ### 6. Key results

# %%
for t in comp.sort_values("rank").index:
    r = scorecard.loc[t]
    print(f"{t:<14} risk {r.risk_score:5.1f} {r.risk_tier:<6} | util {r.util_p99_based:5.1%} ({r.status}) | gap {r.reliability_gap:+.1%} | "
          f"trend {r.drop_trend_pp:+.2f} pp | anomalies/wk {r.anomalies_per_week:4.1f} | maint {r.next_maintenance_start:%a %d %b %H:%M}")
print(f"\nMax-hour vs clean p99 baseline gap: {base.max_vs_p99.round(2).to_dict()}")

# %% [markdown]
# ## Conclusion
# The key-results cell above is the source of every figure quoted here.
# - **Capacity baseline.** Los Angeles' single highest hour is 190% above its clean 99th-percentile hour because it is the flash crowd; elsewhere the gap is 8–19%. Basing capacity on the maximum hour would make Los Angeles look nearly empty (32% utilisation) — the clean p99 baseline is the defensible choice.
# - **Capacity outlook.** On the calibrated upper bound, every tower's forecast busy hour sits at 89–93% of assumed capacity. Because capacity is an assumption (1.25 × baseline), this mainly says that the assumed 25% headroom is being used up by traffic growth; real capacity data is needed before investment decisions.
# - **Risk ranking.** Los Angeles is High risk (score 72) and stays in the top two under every alternative weighting: structural reliability gap (+23% drops vs load-adjusted expectation), a rising drop rate and anomaly load. Sacramento is Medium (56), driven by its degradation trend and anomalies. Oakland scores Low overall but has the largest structural reliability gap (+27%), which the playbook still routes to field engineering.
# - **Maintenance.** Each tower's best 3-hour window falls overnight (mostly Sunday 28 May), at 16–19% of its forecast busy-hour traffic.
#
# ## Recommendations
# - Adopt the clean p99 baseline for `Capacity per Hour` in Power BI and replace the assumed multiplier with engineering capacity figures when available (Phase 4 change, needs approval).
# - Act on the playbook: Los Angeles — field review, capacity relief and NOC anomaly review; Sacramento — investigate the drop-rate rise flagged by CUSUM; Oakland — field engineering review.
# - Load `tower_scorecard.csv`, `anomaly_log.csv`, `python_forecast_hourly.csv`, `maintenance_windows.csv`, `capacity_outlook.csv` and `hypothesis_verdicts.csv` into the model as the Python Analytics tables (Phase 4).
# - Review risk tiers weekly and re-run notebooks 05–08 after each data refresh.
