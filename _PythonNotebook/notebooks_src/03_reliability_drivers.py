# %% [markdown]
# # 03 — Reliability Drivers
#
# ## Introduction & Hypotheses
# Notebook 02 showed that towers and day types differ. This notebook asks *why*: is the drop rate driven by load, and what else matters once load is accounted for?
#
# | ID | Hypothesis |
# |---|---|
# | **H2** | Drop rate rises with traffic load (congestion effect). |
#
# ## Review
# - Radio resources are shared: as utilisation approaches capacity, admission and handover failures rise, so drop rates are expected to climb non-linearly at high load (Erlang-B blocking theory).
# - Comparing busy and quiet hours alone confounds load with time of day (people behave differently in the evening). A regression with load *and* daypart separates the two.
# - Drops are counts out of trials, so a **binomial generalised linear model (GLM)** with a logit link is the right model; coefficients become odds ratios.
#
# ## Methodology
# 1. **Relative load** per tower-hour = records ÷ the tower's own 99th-percentile hourly records (so towers of different size are comparable; 1.0 ≈ a typical busy hour).
# 2. Drop rate by load decile per tower.
# 3. Peak (17:00–21:59) vs off-peak: two-proportion z-test.
# 4. Binomial GLM: dropped / records ~ relative load + tower + daypart + day type + call share. Fitted on all tower-hours and, as a sensitivity check, excluding hours inside logged incidents.
# 5. Call vs text drop rates (status × type table).
#
# **Decision rule (set before testing):** H2 is Supported if the load odds ratio is > 1 with a 95% interval excluding 1 in both fits and the peak/off-peak gap is ≥ 1 percentage point.

# %%
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from src.common import *
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.proportion import proportions_ztest

NB_ID = "03"
hourly = load("network_hourly")
outcomes = load("call_outcomes_hourly")
incidents = load("incidents")

p99 = hourly.groupby("Tower").Records.quantile(0.99).rename("p99")
h = hourly.merge(p99, left_on="Tower", right_index=True)
h["load"] = h.Records / h.p99
h["drop_rate"] = h.Dropped / h.Records
h["call_share"] = h.Calls / h.Records
h["in_incident"] = False
for _, inc in incidents.iterrows():
    h.loc[(h.Tower == inc.Tower) & (h.Timestamp >= inc.Start.floor("h")) & (h.Timestamp <= inc.End), "in_incident"] = True
print(f"{len(h):,} tower-hours; {h.in_incident.sum()} inside logged incidents")
p99.round(0)

# %% [markdown]
# ## Analysis
# ### 1. Drop rate by load decile

# %%
h["load_decile"] = h.groupby("Tower").load.transform(lambda s: pd.qcut(s, 10, labels=False) + 1)
dec = h[~h.in_incident].groupby(["Tower", "load_decile"]).agg(drop=("Dropped", "sum"), rec=("Records", "sum"), load=("load", "mean")).reset_index()
dec["rate"] = dec["drop"] / dec["rec"]
net_dec = h[~h.in_incident].groupby("load_decile").agg(drop=("Dropped", "sum"), rec=("Records", "sum"))
net_dec["rate"] = net_dec["drop"] / net_dec["rec"]

fig, ax = plt.subplots(figsize=(9, 4.2))
for tower in TOWER_ORDER:
    t = dec[dec.Tower == tower]
    ax.plot(t.load_decile, t.rate, color=TOWER_COLOURS[tower], lw=1.6, marker="o", ms=4, label=tower)
ax.plot(net_dec.index, net_dec.rate, color=INK, lw=2.6, ls="--", label="Network")
ax.set_xticks(range(1, 11))
ax.set_xlabel("Load decile within each tower (1 = quietest 10% of hours, 10 = busiest)")
pct_axis(ax, decimals=1)
ax.set_title("Drop rate rises with load at every tower (incident hours excluded)")
ax.legend(ncol=4, loc="upper left")
save_fig(fig, NB_ID, "drop_rate_by_load_decile")
plt.show()
print(f"Network drop rate: decile 1 {net_dec.rate.iloc[0]:.2%} -> decile 10 {net_dec.rate.iloc[-1]:.2%} "
      f"({net_dec.rate.iloc[-1] / net_dec.rate.iloc[0]:.1f}x)")

# %% [markdown]
# ### 2. Peak vs off-peak

# %%
pk = h.groupby("Period").agg(drop=("Dropped", "sum"), rec=("Records", "sum"))
pk["rate"] = pk["drop"] / pk["rec"]
z, p_peak = proportions_ztest(pk["drop"].values, pk["rec"].values)
gap_pp = (pk.loc["Peak", "rate"] - pk.loc["Off-peak", "rate"]) * 100
h_eff = cohens_h(pk.loc["Peak", "rate"], pk.loc["Off-peak", "rate"])
print(f"Peak {pk.loc['Peak','rate']:.2%} vs off-peak {pk.loc['Off-peak','rate']:.2%}: gap {gap_pp:.2f} pp, z = {z:.1f}, p {fmt_p(p_peak)}, Cohen's h = {h_eff:.3f}")
pk

# %% [markdown]
# ### 3. Binomial GLM — does load matter once time of day, tower and mix are controlled?

# %%
h["not_dropped"] = h.Records - h.Dropped
h["load10"] = h.load * 10  # coefficient per +0.1 relative load (10 percentage points of the tower's busy hour)
formula = "load10 + C(Tower, Treatment('San Diego')) + C(Daypart, Treatment('Morning')) + C(Q('Day Type')) + call_share"

def fit(df):
    model = smf.glm(f"Dropped + not_dropped ~ {formula}", data=df, family=sm.families.Binomial()).fit()
    return model

m_all = fit(h)
m_clean = fit(h[~h.in_incident])

def odds_table(m):
    t = pd.DataFrame({"odds_ratio": np.exp(m.params), "ci_low": np.exp(m.conf_int()[0]), "ci_high": np.exp(m.conf_int()[1]), "p": m.pvalues})
    t.index = (t.index.str.replace("C(Tower, Treatment('San Diego'))[T.", "Tower: ", regex=False)
                     .str.replace("C(Daypart, Treatment('Morning'))[T.", "Daypart: ", regex=False)
                     .str.replace("C(Q('Day Type'))[T.", "Day type: ", regex=False).str.replace("]", "", regex=False))
    return t

ot = odds_table(m_clean)
print(f"Excluding incident hours: deviance explained (pseudo R², McFadden) = {1 - m_clean.llf / m_clean.llnull:.3f}")
ot.round(4)

# %%
load_or = pd.DataFrame({
    "fit": ["All tower-hours", "Excluding incident hours"],
    "odds_ratio_per_+10pp_load": [np.exp(m_all.params["load10"]), np.exp(m_clean.params["load10"])],
    "ci_low": [np.exp(m_all.conf_int().loc["load10", 0]), np.exp(m_clean.conf_int().loc["load10", 0])],
    "ci_high": [np.exp(m_all.conf_int().loc["load10", 1]), np.exp(m_clean.conf_int().loc["load10", 1])],
    "p": [m_all.pvalues["load10"], m_clean.pvalues["load10"]],
})
load_or.round(4)

# %%
plot = ot.drop(index=["Intercept"]).copy()
plot = plot.loc[[i for i in plot.index if i != "call_share"]]
plot = plot.sort_values("odds_ratio")
fig, ax = plt.subplots(figsize=(8, 4.2))
y = np.arange(len(plot))
colours = [RED if i == "load10" else GREY for i in plot.index]
ax.hlines(y, plot.ci_low, plot.ci_high, color=LIGHT_GREY, lw=5)
ax.scatter(plot.odds_ratio, y, color=colours, s=50, zorder=3)
ax.axvline(1, color=MUTED, lw=1, ls="--")
labels = ["Load (+10 pp of busy hour)" if i == "load10" else i for i in plot.index]
ax.set_yticks(y, labels)
for yi, v, hi in zip(y, plot.odds_ratio, plot.ci_high):
    ax.annotate(f"{v:.2f}", (hi, yi), xytext=(5, 0), textcoords="offset points", va="center", fontsize=8.5)
ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
ax.set_xlabel("Odds ratio for a drop (1 = no effect; reference: San Diego, Morning, Weekday)")
ax.set_title("Binomial GLM: drivers of a dropped event (incident hours excluded)")
save_fig(fig, NB_ID, "glm_odds_ratios")
plt.show()

# %% [markdown]
# ### 4. Calls vs texts

# %%
ct = outcomes.pivot_table(index="Service Type", columns="Status", values="Records", aggfunc="sum")
ct["total"] = ct.sum(axis=1)
ct["drop_rate"] = ct.Dropped / ct.total
ct["miss_rate"] = ct.Missed / ct.total
z_ct, p_ct = proportions_ztest(ct.Dropped.values, ct.total.values)
dur = outcomes.groupby(["Service Type", "Status"]).agg(sec=("Total Duration Seconds", "sum"), n=("Records", "sum"))
dur["avg_seconds"] = dur.sec / dur.n
print(f"Call drop rate {ct.loc['Call','drop_rate']:.2%} vs text {ct.loc['Text','drop_rate']:.2%}: z = {z_ct:.1f}, p {fmt_p(p_ct)}")
display(ct.round(4))
dur[["avg_seconds"]].round(1)

# %% [markdown]
# ### 5. Key results and verdict

# %%
or_all, or_clean = load_or.iloc[0], load_or.iloc[1]
supported = (or_all.ci_low > 1) and (or_clean.ci_low > 1) and (gap_pp >= 1)
oak = ot.loc["Tower: Oakland"]
key = {
    "network drop rate, quietest vs busiest load decile": f"{net_dec.rate.iloc[0]:.2%} -> {net_dec.rate.iloc[-1]:.2%}",
    "peak vs off-peak gap (pp)": round(gap_pp, 2),
    "load odds ratio per +10pp (all hours)": f"{or_all.iloc[1]:.3f} [{or_all.ci_low:.3f}, {or_all.ci_high:.3f}]",
    "load odds ratio per +10pp (excluding incidents)": f"{or_clean.iloc[1]:.3f} [{or_clean.ci_low:.3f}, {or_clean.ci_high:.3f}]",
    "Oakland vs San Diego odds ratio (load-adjusted)": f"{oak.odds_ratio:.2f} [{oak.ci_low:.2f}, {oak.ci_high:.2f}]",
    "call vs text drop rate": f"{ct.loc['Call','drop_rate']:.2%} vs {ct.loc['Text','drop_rate']:.2%}",
    "avg answered vs dropped call (s)": f"{dur.loc[('Call','Answered'),'avg_seconds']:.0f} vs {dur.loc[('Call','Dropped'),'avg_seconds']:.0f}",
}
for k, v in key.items():
    print(f"{k:<52} {v}")
record_verdict(
    "H2", "Drop rate rises with traffic load (congestion effect).", "Supported" if supported else "Rejected",
    f"Network drop rate climbs from {net_dec.rate.iloc[0]:.2%} in the quietest load decile to {net_dec.rate.iloc[-1]:.2%} in the busiest; "
    f"peak hours drop {gap_pp:.2f} pp more than off-peak (p {fmt_p(p_peak)}). Controlling for tower, daypart, day type and call mix, "
    f"each +10 pp of relative load multiplies the odds of a drop by {or_clean.iloc[1]:.3f} (95% CI {or_clean.ci_low:.3f}–{or_clean.ci_high:.3f}).",
    "Relative load uses each tower's 99th-percentile hour as a capacity proxy; true capacity data would sharpen the estimate. Simulated data.", NB_ID)

# %% [markdown]
# ## Conclusion
# The key-results cell above is the source of every figure quoted here.
# - **H2 Supported.** Drop rate rises steadily with load at every tower, and the effect survives controls for tower, daypart, day type and call mix, with or without incident hours. It is a congestion effect, not a time-of-day artefact.
# - Tower differences remain after adjusting for load: Oakland and Los Angeles carry almost twice San Diego's odds of a drop at the same load, so their higher drop rates are structural (coverage or equipment), not caused by being busier.
# - Voice calls drop more often than texts, and dropped calls end after roughly a third of a normal call's length, so customers notice them.
#
# ## Recommendations
# - Use load-adjusted reliability (the GLM's tower effects) when comparing towers, so busy towers are not unfairly penalised.
# - Prioritise capacity relief where forecast busy-hour load is highest (notebook 08) — it lowers drops directly.
# - Send Oakland and Los Angeles to field engineering: their excess drop rates are not explained by load.
