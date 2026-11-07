# %% [markdown]
# # 06 — Anomaly Detection
#
# ## Introduction & Hypotheses
# The report currently flags a tower-hour as anomalous when actual volume falls outside the R Prophet 95% interval. This notebook asks whether those flags find real problems, and builds a better detector set that catches every kind of incident.
#
# | ID | Hypothesis |
# |---|---|
# | **H7** | Flagged anomalies are concentrated at the morning and evening load transitions, i.e. they reflect model fit rather than true faults. |
#
# ## Review
# - A single volume detector can only see volume incidents. Faults that leave traffic unchanged (a slow signalling plane, a gradual radio degradation) need detectors on **drop rate** and **signalling latency** (ITU-T E.800 separates accessibility, retainability and integrity for this reason).
# - **Robust z-scores** (median/MAD) resist the very outliers they are meant to find (Rousseeuw & Croux, 1993). **CUSUM** accumulates small persistent shifts and detects drifts that never cross a single-point threshold (Page, 1954). **Isolation Forest** isolates multivariate outliers without labels (Liu, Ting & Zhou, 2008).
# - The simulated data contains a ground-truth incident log, so detectors can be scored for recall, precision and time to detect.
#
# ## Methodology
# Baselines use the first four weeks (1–28 Apr) only, so later incidents cannot contaminate them (San Jose's 24–25 Apr incident hours are removed from the baseline).
#
# | Detector | Signal | Rule |
# |---|---|---|
# | D1 Forecast interval | Volume vs R Prophet 95% interval | outside the interval (current report logic) |
# | D2 Volume remainder | MSTL remainder of hourly volume | robust \|z\| (scale per tower × hour) above the tower's baseline 99.5th percentile |
# | D3 Drop-rate z | Drops vs expected for tower × hour × day type | binomial z, scaled by baseline spread, > 3 |
# | D4 Signalling z | Avg PCMD duration vs tower × hour baseline | robust z > 4 |
# | D5 Isolation Forest | D2–D4 scores + load | top 1% isolation score |
# | D6 CUSUM | D3 z-scores per tower | one-sided upper CUSUM, k = 0.5, h = 8 |
#
# Scoring: an incident is **detected** if any of its tower-hours is flagged; **time to detect** = hours from incident start to the first flag; **precision** = share of flags that fall inside an incident window (tower-hour level). A **consensus** flag needs two detectors, or CUSUM alone (drifts are by design single-signal).
#
# **Decision rule for H7:** Supported if at least half of D1's flags outside incidents fall in the ramp hours (the six hours with the steepest load change) **and** ramp hours are over-represented (binomial test p < 0.05).

# %%
import sys, warnings
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from src.common import *
from statsmodels.tsa.seasonal import MSTL
from sklearn.ensemble import IsolationForest
warnings.filterwarnings("ignore")

NB_ID = "06"
hourly = load("network_hourly")
forecast = load("forecast_hourly")
signalling = load("signalling_hourly")
incidents = load("incidents")
BASE_END = pd.Timestamp("2023-04-28 23:00")

df = hourly[["Tower", "Timestamp", "Date", "Hour", "Day Type", "Records", "Dropped"]].copy()
sig = signalling.groupby(["Tower", "Timestamp"]).agg(proc=("Procedures", "sum"), ms=("Total Duration ms", "sum")).reset_index()
sig["avg_ms"] = sig.ms / sig.proc
df = df.merge(sig[["Tower", "Timestamp", "avg_ms"]], on=["Tower", "Timestamp"], how="left")
fc = forecast[forecast["Is Future"] == "No"][["Tower", "Timestamp", "Anomaly Type", "Anomaly Importance"]]
df = df.merge(fc, on=["Tower", "Timestamp"], how="left")

df["incident_id"] = None
for _, inc in incidents.iterrows():
    m = (df.Tower == inc.Tower) & (df.Timestamp >= inc.Start.floor("h")) & (df.Timestamp <= inc.End)
    df.loc[m, "incident_id"] = inc["Incident ID"]
df["in_incident"] = df.incident_id.notna()
baseline = (df.Timestamp <= BASE_END) & ~df.in_incident
print(f"{len(df):,} tower-hours; {df.in_incident.sum()} inside incidents; baseline {baseline.sum():,} tower-hours")
incidents[["Incident ID", "Tower", "Incident Type", "Start", "End", "Expected Signature"]]

# %% [markdown]
# ## Analysis
# ### 1. Detector scores

# %%
def robust_z(x, ref):
    med = np.median(ref)
    mad = np.median(np.abs(ref - med)) * 1.4826
    return (x - med) / mad

# D1: current report logic
df["D1"] = df["Anomaly Type"].isin(["Above range", "Below range"])

# D2: MSTL remainder of volume, robust z against the tower's baseline remainders
df["vol_resid"] = np.nan
for t in TOWER_ORDER:
    s = df[df.Tower == t].set_index("Timestamp").Records.astype(float).asfreq("h")
    res = MSTL(s, periods=(24, 168), stl_kwargs={"robust": True}).fit()
    df.loc[df.Tower == t, "vol_resid"] = res.resid.to_numpy()
# Remainders are much larger at busy hours, so the robust scale is set per tower x hour of day
df["vol_z"] = np.nan
for (t, hr), g in df.groupby(["Tower", "Hour"]):
    df.loc[g.index, "vol_z"] = robust_z(g.vol_resid, g.loc[baseline.loc[g.index], "vol_resid"])
# The remainder is heavy-tailed even in the clean baseline (MSTL's smoothed seasonal terms leave weekday-specific
# shape behind), so a fixed |z| cut-off over-fires. Use an empirical threshold: each tower's baseline 99.5th
# percentile of |z|, i.e. a 0.5% target false-alarm rate.
vol_thr = df[baseline].assign(a=lambda d: d.vol_z.abs()).groupby("Tower").a.quantile(0.995)
print("Volume |z| threshold by tower (baseline 99.5th percentile):", vol_thr.round(1).to_dict())
df["D2"] = df.vol_z.abs() > df.Tower.map(vol_thr)

# D3: drop-rate binomial z vs expected rate for tower x hour x day type (baseline), scaled by baseline spread
exp_rate = (df[baseline].groupby(["Tower", "Hour", "Day Type"]).agg(d=("Dropped", "sum"), n=("Records", "sum")))
exp_rate["p_exp"] = exp_rate.d / exp_rate.n
df = df.merge(exp_rate[["p_exp"]], left_on=["Tower", "Hour", "Day Type"], right_index=True, how="left")
df["drop_z_raw"] = (df.Dropped - df.Records * df.p_exp) / np.sqrt(df.Records * df.p_exp * (1 - df.p_exp))
sigma = df[baseline].groupby("Tower").drop_z_raw.std()
df["drop_z"] = df.drop_z_raw / df.Tower.map(sigma)
df["D3"] = df.drop_z > 3

# D4: signalling latency robust z vs tower x hour baseline
df["ms_z"] = np.nan
for (t, hr), g in df.groupby(["Tower", "Hour"]):
    ref = g.loc[baseline.loc[g.index], "avg_ms"]
    df.loc[g.index, "ms_z"] = robust_z(g.avg_ms, ref)
df["D4"] = df.ms_z > 4

# D5: Isolation Forest on the standardised signals plus relative load
df["load"] = df.Records / df.groupby("Tower").Records.transform(lambda s: s.quantile(0.99))
X = df[["vol_z", "drop_z", "ms_z", "load"]].fillna(0).to_numpy()
iso = IsolationForest(n_estimators=300, contamination=0.01, random_state=SEED).fit(X[baseline.to_numpy()])
df["iso_score"] = -iso.score_samples(X)
df["D5"] = df.iso_score > np.quantile(df.iso_score[baseline], 0.99)

# D6: one-sided CUSUM on drop z-scores per tower (k = 0.5, h = 8), reset after an alarm
df = df.sort_values(["Tower", "Timestamp"]).reset_index(drop=True)
df["cusum"], df["D6"] = 0.0, False
for t in TOWER_ORDER:
    idx = df.index[df.Tower == t]
    c, out, alarm = 0.0, [], []
    for z in df.loc[idx, "drop_z"].fillna(0):
        c = max(0.0, c + z - 0.5)
        alarm.append(c > 8)
        out.append(c)
        if c > 8:
            c = 0.0
    df.loc[idx, "cusum"], df.loc[idx, "D6"] = out, alarm

DET = ["D1", "D2", "D3", "D4", "D5", "D6"]
NAMES = {"D1": "Forecast interval (current)", "D2": "Volume remainder", "D3": "Drop-rate z", "D4": "Signalling z",
         "D5": "Isolation Forest", "D6": "CUSUM drift", "Consensus": "Consensus"}
df["n_detectors"] = df[DET[:5]].sum(axis=1)
df["Consensus"] = (df.n_detectors >= 2) | df.D6
df[DET + ["Consensus"]].sum().rename(index=NAMES).rename("flagged tower-hours").to_frame()

# %% [markdown]
# ### 2. Scoring against the incident log

# %%
rows = []
for d in DET + ["Consensus"]:
    flags = df[df[d]]
    precision = flags.in_incident.mean() if len(flags) else np.nan
    detected, ttd = [], []
    for _, inc in incidents.iterrows():
        f = flags[flags.incident_id == inc["Incident ID"]]
        detected.append(len(f) > 0)
        ttd.append((f.Timestamp.min() - inc.Start.floor("h")) / pd.Timedelta(hours=1) if len(f) else np.nan)
    inc_hours = df.in_incident.sum()
    rows.append({"detector": NAMES[d], "flags": len(flags), "precision": precision,
                 "incident_hours_flagged": flags.in_incident.sum() / inc_hours,
                 "incidents_detected": sum(detected), "false_flags_per_week": (~flags.in_incident).sum() / (len(df) / 6 / 168),
                 **{f"{inc} ({typ})": (f"{h:.0f} h" if not np.isnan(h) else "missed") for inc, typ, h in
                    zip(incidents["Incident ID"], incidents["Incident Type"], ttd)}})
scorecard = pd.DataFrame(rows).set_index("detector")
scorecard.round(3)

# %%
fig, ax = plt.subplots(figsize=(11, 3.8))
order = list(scorecard.index)
inc_cols = [c for c in scorecard.columns if c.startswith("INC")]
grid = np.array([[0 if scorecard.loc[d, c] == "missed" else 1 for c in inc_cols] for d in order])
ax.imshow(grid, cmap=mpl.colors.ListedColormap(["#F2F2F2", "#F6C3C3"]), aspect="auto")
for i, d in enumerate(order):
    for j, c in enumerate(inc_cols):
        v = scorecard.loc[d, c]
        ax.text(j, i, "missed" if v == "missed" else f"caught after {v}", ha="center", va="center", fontsize=8.5,
                color=MUTED if v == "missed" else INK)
ax.set_xticks(range(len(inc_cols)), [c.replace(" (", "\n(") for c in inc_cols], fontsize=8.5)
ax.set_yticks(range(len(order)), [f"{d}  (precision {scorecard.loc[d,'precision']:.0%})" for d in order])
ax.grid(False)
ax.set_title("Which detector catches which incident, and how fast")
save_fig(fig, NB_ID, "detector_incident_matrix")
plt.show()

# %% [markdown]
# ### 3. H7 — Are the current flags a model-fit artefact?

# %%
prof = df.groupby("Hour").Records.mean()
ramp = (prof - prof.shift(1, fill_value=prof.iloc[-1])).abs()
ramp_hours = sorted(ramp.nlargest(6).index.tolist())
d1_out = df[df.D1 & ~df.in_incident]
share_ramp = d1_out.Hour.isin(ramp_hours).mean()
binom = stats.binomtest(int(d1_out.Hour.isin(ramp_hours).sum()), len(d1_out), p=6 / 24, alternative="greater")
d1_in_share = df[df.D1].in_incident.mean()
print(f"Ramp hours (steepest hour-to-hour load change): {ramp_hours}")
print(f"D1 flags: {df.D1.sum()} total, {d1_in_share:.1%} inside incident windows")
print(f"D1 flags outside incidents in ramp hours: {share_ramp:.1%} (expected 25.0% by chance), binomial p {fmt_p(binom.pvalue)}")
by_hour = df[df.D1 & ~df.in_incident].groupby("Hour").size().reindex(range(24), fill_value=0)

fig, ax = plt.subplots(figsize=(9, 3.2))
ax.bar(by_hour.index, by_hour.values, color=[RED if h in ramp_hours else LIGHT_GREY for h in by_hour.index], width=0.8)
ax.set_xticks(range(0, 24, 2), [f"{h:02d}:00" for h in range(0, 24, 2)])
ax.set_title("Current forecast-interval flags outside incidents, by hour (red = ramp hours)")
ax.set_ylabel("Flagged tower-hours")
save_fig(fig, NB_ID, "current_flags_by_hour")
plt.show()

# %%
h7 = "Supported" if (share_ramp >= 0.5 and binom.pvalue < 0.05) else ("Partly Supported" if binom.pvalue < 0.05 else "Rejected")
record_verdict("H7", "Flagged anomalies are concentrated at the morning and evening load transitions (model fit, not faults).", h7,
    f"Of {df.D1.sum()} current flags, {d1_in_share:.1%} fall inside incident windows. Flags outside incidents fall in the six ramp hours "
    f"{ramp_hours} {share_ramp:.1%} of the time vs 25% expected (binomial p {fmt_p(binom.pvalue)}).",
    "Most current flags are false alarms whatever their timing; see the detector scorecard for precision.", NB_ID)

# %% [markdown]
# ### 4. Incident timelines

# %%
fig, axes = plt.subplots(len(incidents), 1, figsize=(12, 2.4 * len(incidents)))
signal_for = {"Signalling slowdown": ("ms_z", "Signalling z", "D4"), "Site outage": ("vol_z", "Volume remainder z", "D2"),
              "Gradual degradation": ("cusum", "CUSUM of drop z", "D6"), "Flash crowd": ("vol_z", "Volume remainder z", "D2")}
for ax, (_, inc) in zip(axes, incidents.sort_values("Start").iterrows()):
    col, label, det = signal_for[inc["Incident Type"]]
    w = df[(df.Tower == inc.Tower) & (df.Timestamp >= inc.Start - pd.Timedelta(days=3)) & (df.Timestamp <= inc.End + pd.Timedelta(days=2))]
    ax.axvspan(inc.Start, inc.End, color="#F2F2F2", lw=0)
    ax.plot(w.Timestamp, w[col], color=GREY, lw=1)
    f = w[w.Consensus]
    ax.scatter(f.Timestamp, f[col], color=RED, s=14, zorder=3)
    ax.set_title(f"{inc['Incident ID']} {inc.Tower} — {inc['Incident Type']} (grey band = incident; red = consensus flag); signal: {label}", fontsize=10)
    date_axis(ax, interval=1, fmt="%d %b")
fig.tight_layout()
save_fig(fig, NB_ID, "incident_timelines")
plt.show()

# %% [markdown]
# ### 5. Export the anomaly log

# %%
log = df[df[DET].any(axis=1)].copy()
log["detectors"] = log[DET].apply(lambda r: ", ".join(NAMES[d] for d in DET if r[d]), axis=1)
log["severity"] = np.select([log.Consensus & (log.n_detectors >= 3), log.Consensus], ["High", "Medium"], "Low")
log = log.merge(load("towers")[["Tower", "Tower ID"]], on="Tower")
log = log[["Tower", "Tower ID", "Timestamp", "Records", "Dropped", "avg_ms", "vol_z", "drop_z", "ms_z", "cusum", "iso_score",
           *DET, "Consensus", "n_detectors", "severity", "detectors", "incident_id"]]
log.rename(columns={"avg_ms": "avg_procedure_ms", "incident_id": "incident_id_ground_truth"}).to_csv(OUTPUTS / "anomaly_log.csv", index=False)
scorecard.to_csv(OUTPUTS / "detector_scorecard.csv")
df[["Tower", "Timestamp", "vol_z", "drop_z", "ms_z", "cusum", "iso_score", *DET, "Consensus"]].to_parquet(DATA / "06_detector_scores.parquet", index=False)
print(f"anomaly_log.csv: {len(log):,} flagged tower-hours; consensus {int(log.Consensus.sum())}; severity {log.severity.value_counts().to_dict()}")

# %% [markdown]
# ### 6. Key results

# %%
for d in scorecard.index:
    r = scorecard.loc[d]
    print(f"{d:<30} flags {int(r['flags']):>4}  precision {r['precision']:6.1%}  incident hours flagged {r['incident_hours_flagged']:5.1%}  incidents {int(r['incidents_detected'])}/4  "
          f"false flags/week {r['false_flags_per_week']:5.1f}")

# %% [markdown]
# ## Conclusion
# The key-results cells above are the source of every figure quoted here.
# - **The current report logic is mostly noise.** The forecast-interval rule raises 332 flags, only 5.1% inside an incident (about 39 false flags a week). It misses the San Jose signalling slowdown entirely, and its Sacramento "hit" comes 10 hours in at 5% precision — a chance hit, not detection.
# - **H7 Partly Supported.** Outside incidents, the current flags are over-represented in the six ramp hours (45.7% vs 25% expected, p < 0.001) but fall short of the 50% threshold: they reflect model fit around load transitions and the evening peak, not faults.
# - **Each incident type has a natural detector.** Signalling z catches the San Jose slowdown in the first hour at 75% precision; the volume remainder and Isolation Forest catch the outage and the flash crowd in the first hour; CUSUM and drop-rate z catch Sacramento's gradual degradation after 38–42 hours, which no volume detector can do reliably.
# - **The consensus rule catches all four incidents** with 41% precision and about 14 false flags a week — eight times the current precision with roughly a third of the false alarms — and flags 35% of incident hours versus 8% today.
#
# ## Recommendations
# - Replace the single forecast-interval flag in Power BI with the consensus detector set (Phase 4), carrying severity and the contributing detectors on every flag.
# - Route alerts by detector: volume → capacity and field operations; signalling → core-network team; drop-rate z / CUSUM → radio optimisation.
# - Re-baseline thresholds monthly on a clean window and review the CUSUM limit as more real incidents are logged.
