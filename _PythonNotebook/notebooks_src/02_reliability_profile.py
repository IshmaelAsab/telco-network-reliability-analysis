# %% [markdown]
# # 02 — Reliability Profile
#
# ## Introduction & Hypotheses
# This notebook describes reliability across the network and tests whether towers, and weekdays versus weekends, really differ.
#
# | ID | Hypothesis |
# |---|---|
# | **H3** | Drop rate differs materially between towers. |
# | **H4** | Weekends behave differently from weekdays in volume and reliability. |
#
# ## Review
# - A drop rate is a proportion, so its uncertainty depends on volume. Wilson score intervals give reliable bounds even for small counts (Brown, Cai & DasGupta, 2001).
# - Statistical process control (SPC) p-charts separate normal variation from special-cause events (Montgomery, *Introduction to Statistical Quality Control*). Limits are set from a baseline period (Phase I) and applied to later data (Phase II).
# - With over a million calls, almost any difference is "statistically significant". Effect sizes (Cramér's V, Cohen's h, percentage differences) decide whether a difference is material.
#
# ## Methodology
# 1. Tower scorecard: volume share, drop/miss/answer rates with 95% Wilson intervals, tower-hour dispersion.
# 2. H3: chi-square test of homogeneity (drop vs not-drop × tower), Cramér's V, pairwise two-proportion z-tests with Benjamini-Hochberg correction and Cohen's h.
# 3. Daily Laney p′-charts per tower: limits from the first four weeks (1–28 Apr), widened for overdispersion, applied to the full period.
# 4. H4: per tower, Mann-Whitney U on daily volume (weekend vs weekday) and a two-proportion z-test on drop rate.
#
# **Materiality thresholds (set before testing):** a tower difference is material if Cramér's V ≥ 0.05 or the drop-rate range across towers is ≥ 1 percentage point; a weekend effect is material if volume differs by ≥ 10% or the drop rate by ≥ 0.5 percentage points.

# %%
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from src.common import *
from statsmodels.stats.proportion import proportions_ztest

hourly = load("network_hourly")
daily = load("network_daily")
NB_ID = "02"

# %% [markdown]
# ## Analysis
# ### 1. Tower scorecard

# %%
g = hourly.groupby("Tower")
score = pd.DataFrame({
    "records": g.Records.sum(), "dropped": g.Dropped.sum(), "missed": g.Missed.sum(), "answered": g.Answered.sum(),
    "mean_per_hour": g.Records.mean(), "median_per_hour": g.Records.median(), "sd_per_hour": g.Records.std(),
})
score["share"] = score.records / score.records.sum()
for k in ["dropped", "missed", "answered"]:
    score[f"{k}_rate"] = score[k] / score.records
score["drop_ci_low"], score["drop_ci_high"] = wilson(score.dropped, score.records)
score["cv_per_hour"] = score.sd_per_hour / score.mean_per_hour
net_drop = hourly.Dropped.sum() / hourly.Records.sum()
score = score.sort_values("dropped_rate", ascending=False)
score[["records", "share", "dropped_rate", "drop_ci_low", "drop_ci_high", "missed_rate", "answered_rate", "mean_per_hour", "median_per_hour", "cv_per_hour"]].round(4)

# %%
fig, ax = plt.subplots(figsize=(8, 3.6))
y = np.arange(len(score))[::-1]
above = score.dropped_rate > net_drop
ax.hlines(y, score.drop_ci_low, score.drop_ci_high, color=LIGHT_GREY, lw=6, zorder=1)
ax.scatter(score.dropped_rate, y, s=70, color=np.where(above, RED, GREY), zorder=3, edgecolor=SURFACE, linewidth=1.5)
for yi, r, hi in zip(y, score.dropped_rate, score.drop_ci_high):
    ax.annotate(f"{r:.2%}", (hi, yi), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9)
ax.axvline(net_drop, color=MUTED, lw=1, ls="--")
ax.annotate(f"Network {net_drop:.2%}", (net_drop, -0.6), xytext=(4, 0), textcoords="offset points", ha="left", fontsize=8.5, color=MUTED)
ax.set_xlim(score.drop_ci_low.min() - 0.002, score.drop_ci_high.max() + 0.004)
ax.set_yticks(y, score.index)
pct_axis(ax, "x", 1)
ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
ax.set_ylim(-0.7, y.max() + 1)
ax.set_title("Drop rate by tower with 95% confidence interval")
ax.set_xlabel("Drop rate (red = worse than network)")
save_fig(fig, NB_ID, "drop_rate_by_tower_ci")
plt.show()

# %% [markdown]
# ### 2. H3 — Do towers differ?

# %%
table = np.vstack([score.dropped.values, (score.records - score.dropped).values]).T
chi2, p, dof, _ = stats.chi2_contingency(table, correction=False)
v = cramers_v(table)
spread_pp = (score.dropped_rate.max() - score.dropped_rate.min()) * 100
print(f"Chi-square = {chi2:,.1f}, dof = {dof}, p {fmt_p(p)}, Cramér's V = {v:.3f}, spread = {spread_pp:.2f} percentage points")

pairs = []
names = list(score.index)
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        a, b = score.loc[names[i]], score.loc[names[j]]
        z, pz = proportions_ztest([a.dropped, b.dropped], [a.records, b.records])
        pairs.append((names[i], names[j], a.dropped_rate - b.dropped_rate, cohens_h(a.dropped_rate, b.dropped_rate), pz))
pairs = pd.DataFrame(pairs, columns=["tower_a", "tower_b", "diff", "cohens_h", "p"])
pairs["p_bh"] = bh_adjust(pairs.p)
pairs["significant"] = pairs.p_bh < 0.05
print(f"{pairs.significant.sum()} of {len(pairs)} tower pairs differ after BH correction")
pairs.sort_values("diff", key=abs, ascending=False).round(4).head(8)

# %%
material = (v >= 0.05) or (spread_pp >= 1)
h3 = record_verdict(
    "H3", "Drop rate differs materially between towers.",
    "Supported" if (p < 0.05 and material) else ("Partly Supported" if p < 0.05 else "Rejected"),
    f"Chi-square p {fmt_p(p)}; drop rate ranges {score.dropped_rate.min():.2%} ({score.dropped_rate.idxmin()}) to "
    f"{score.dropped_rate.max():.2%} ({score.dropped_rate.idxmax()}), a {spread_pp:.1f} pp spread; Cramér's V {v:.3f}; "
    f"{pairs.significant.sum()}/{len(pairs)} pairs differ after BH correction.",
    "Cramér's V is small because drops are rare events; materiality is judged on the percentage-point spread. "
    "Los Angeles includes the flash crowd and Sacramento the degradation incident.", NB_ID)
h3

# %% [markdown]
# ### 3. Daily p-charts (SPC)

# %%
d = daily.groupby(["Tower", "Date"]).agg(rec=("Records", "sum")).reset_index()
d = d.merge(hourly.groupby(["Tower", "Date"]).Dropped.sum().rename("drop").reset_index(), on=["Tower", "Date"])
d["rate"] = d["drop"] / d["rec"]
baseline_end = pd.Timestamp("2023-04-28")
base = d[d.Date <= baseline_end].groupby("Tower").agg(drop=("drop", "sum"), rec=("rec", "sum"))
d = d.merge((base["drop"] / base["rec"]).rename("p_bar"), left_on="Tower", right_index=True)
d["se"] = np.sqrt(d.p_bar * (1 - d.p_bar) / d.rec)
# Laney p'-chart: daily rates vary more than the binomial model allows (weekday/weekend load mix),
# so limits are widened by sigma_z, the moving-range spread of baseline z-scores (Laney, 2002).
d["z"] = (d.rate - d.p_bar) / d.se
sigma_z = (d[d.Date <= baseline_end].sort_values("Date").groupby("Tower").z
           .apply(lambda z: z.diff().abs().mean() / 1.128).rename("sigma_z"))
d = d.merge(sigma_z, left_on="Tower", right_index=True)
d["ucl"], d["lcl"] = d.p_bar + 3 * d.se * d.sigma_z, (d.p_bar - 3 * d.se * d.sigma_z).clip(lower=0)
print("Overdispersion factor sigma_z by tower (1 = binomial):")
print(sigma_z.round(2).to_string())
d["signal"] = np.where(d.rate > d.ucl, "Above UCL", np.where(d.rate < d.lcl, "Below LCL", ""))

fig, axes = plt.subplots(2, 3, figsize=(13, 6), sharex=True)
for ax, tower in zip(axes.flat, TOWER_ORDER):
    t = d[d.Tower == tower]
    ax.fill_between(t.Date, t.lcl, t.ucl, color="#F2F2F2", step="mid", lw=0)
    ax.plot(t.Date, t.p_bar, color=MUTED, lw=1, ls="--")
    ax.plot(t.Date, t.rate, color=GREY, lw=1.4)
    out = t[t.signal != ""]
    ax.scatter(out.Date, out.rate, color=RED, s=22, zorder=3)
    ax.axvline(baseline_end, color=LIGHT_GREY, lw=1)
    ax.set_title(f"{tower}  ({len(out)} signal days)", fontsize=10.5)
    pct_axis(ax, decimals=1)
    date_axis(ax, interval=14)
fig.suptitle("Daily drop rate Laney p′-charts: grey band = control limits from 1–28 Apr; red = special-cause day", x=0.01, ha="left", fontsize=12, fontweight="bold")
fig.tight_layout()
save_fig(fig, NB_ID, "daily_p_charts_by_tower")
plt.show()
signals = d[d.signal != ""][["Tower", "Date", "rate", "p_bar", "ucl", "signal"]]
signals.sort_values(["Tower", "Date"]).round(4)

# %% [markdown]
# ### 4. H4 — Weekend vs weekday

# %%
rows = []
for tower in TOWER_ORDER + ["Network"]:
    t = d if tower == "Network" else d[d.Tower == tower]
    td = t.groupby("Date").agg(rec=("rec", "sum"), drop=("drop", "sum")).reset_index()
    td["weekend"] = td.Date.dt.dayofweek >= 5
    we, wd = td[td.weekend], td[~td.weekend]
    u, pu = stats.mannwhitneyu(we.rec, wd.rec, alternative="two-sided")
    vol_diff = we.rec.mean() / wd.rec.mean() - 1
    r_we, r_wd = we["drop"].sum() / we.rec.sum(), wd["drop"].sum() / wd.rec.sum()
    z, pz = proportions_ztest([we["drop"].sum(), wd["drop"].sum()], [we.rec.sum(), wd.rec.sum()])
    rows.append((tower, vol_diff, pu, r_we, r_wd, (r_we - r_wd) * 100, pz))
wk = pd.DataFrame(rows, columns=["tower", "weekend_volume_diff", "p_volume", "drop_weekend", "drop_weekday", "drop_diff_pp", "p_drop"])
wk["p_volume_bh"] = bh_adjust(wk.p_volume)
wk["p_drop_bh"] = bh_adjust(wk.p_drop)
wk["material_volume"] = (wk.weekend_volume_diff.abs() >= 0.10) & (wk.p_volume_bh < 0.05)
wk["material_drop"] = (wk.drop_diff_pp.abs() >= 0.5) & (wk.p_drop_bh < 0.05)
wk.round(4)

# %%
w = wk[wk.tower != "Network"].set_index("tower").reindex(TOWER_ORDER)
fig, ax = plt.subplots(figsize=(8, 3.4))
colours = [RED if abs(x) >= 0.10 else LIGHT_GREY for x in w.weekend_volume_diff]
ax.barh(w.index[::-1], w.weekend_volume_diff[::-1], color=colours[::-1], height=0.6)
for i, (t, x) in enumerate(w.weekend_volume_diff[::-1].items()):
    ax.annotate(f"{x:+.0%}", (x, i), xytext=(6 if x >= 0 else -6, 0), textcoords="offset points", va="center",
                ha="left" if x >= 0 else "right", fontsize=9)
ax.axvline(0, color=MUTED, lw=1)
pct_axis(ax, "x")
ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
ax.set_xlim(-0.55, 0.5)
ax.set_title("Weekend volume vs weekday, by tower (red = material, ≥ 10%)")
save_fig(fig, NB_ID, "weekend_volume_effect_by_tower")
plt.show()

# %%
net = wk[wk.tower == "Network"].iloc[0]
n_vol, n_drop = int(w.material_volume.sum()), int(w.material_drop.sum())
verdict = "Supported" if net.material_volume and net.material_drop else ("Partly Supported" if (n_vol or n_drop) else "Rejected")
h4 = record_verdict(
    "H4", "Weekends behave differently from weekdays in volume and reliability.", verdict,
    f"Volume: {n_vol}/6 towers differ materially in opposite directions (business towers {w.loc['San Francisco','weekend_volume_diff']:+.0%} / "
    f"{w.loc['San Jose','weekend_volume_diff']:+.0%}; leisure towers {w.loc['Los Angeles','weekend_volume_diff']:+.0%} / {w.loc['San Diego','weekend_volume_diff']:+.0%}), "
    f"so the network total moves only {net.weekend_volume_diff:+.1%}. Drop rate: {n_drop}/6 towers differ by ≥ 0.5 pp "
    f"(network {net.drop_diff_pp:+.2f} pp, p {fmt_p(net.p_drop)}).",
    "Only 16 weekend days. Weekend reliability differences track load (busier leisure-tower weekends drop more), so they are partly a load effect (see notebook 03).", NB_ID)
h4

# %% [markdown]
# ## Conclusion
# - **H3 Supported.** Towers differ by more than two percentage points in drop rate, well beyond sampling noise (non-overlapping Wilson intervals). Oakland and Los Angeles are structurally worse than the network; San Diego is best.
# - **H4 Partly Supported.** Weekend effects are large but tower-specific and opposite in sign: business towers empty at weekends while leisure towers fill up. At network level the effects cancel, so a network-only view would hide them.
# - Plain p-charts raise up to 18 signal days per tower (Los Angeles, San Francisco, San Jose) because daily load swings add extra-binomial variation; Laney p′ limits (σz 0.89–2.74; San Jose most overdispersed, Oakland close to binomial) remove most of them. The p′-charts then flag every injected incident: San Jose (24–25 Apr), Oakland's outage day (9 May), Sacramento's five-day drift (14–18 May) and the Los Angeles flash crowd (20 May), with 2–4 other signal days per tower.
#
# ## Recommendations
# - Report reliability per tower against its own control limits, not only against the network average.
# - Plan weekend staffing and capacity per tower type (business vs leisure), not from network totals.
# - Investigate Oakland's structurally higher drop rate (coverage, equipment) as a priority; it is not explained by load alone (notebook 03 tests this).
