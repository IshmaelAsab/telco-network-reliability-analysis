# %% [markdown]
# # 07 — Signalling (PCMD)
#
# ## Introduction & Hypotheses
# Per Call Measurement Data (PCMD) records how long control-plane procedures take. Slow signalling can delay call setup and handovers. This notebook asks whether signalling latency is linked to call failures.
#
# | ID | Hypothesis |
# |---|---|
# | **H8** | Signalling procedure duration (PCMD) is associated with dropped or missed calls. |
#
# ## Review
# - Control-plane latency is a leading indicator of radio and core problems: slow attach/handover procedures raise the chance that a session fails (3GPP TS 32.450 key performance indicators for E-UTRAN).
# - Latency distributions are skewed, so medians, 95th percentiles and non-parametric tests (Kruskal–Wallis) are used rather than means and t-tests.
# - PCMD and CDR records are not linked by a shared key in the feed, so the association is tested at the **tower-hour** level. That is an ecological test: it shows co-movement, not event-level causation.
#
# ## Methodology
# 1. Profile procedure durations by procedure and tower (median, P95, slow-procedure rate > 500 ms).
# 2. Kruskal–Wallis test of hourly average duration across procedures.
# 3. Tower-hour association: Spearman correlation between average procedure duration and drop/miss rates, overall and within towers.
# 4. Binomial GLM of drops (and of misses) on average procedure duration, controlling for relative load, tower and daypart; refit excluding incident hours.
#
# **Decision rule:** H8 is Supported if the duration coefficient is positive with p < 0.05 for drops in both fits; Partly Supported if only one fit or only misses; Rejected otherwise.

# %%
import sys, warnings
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from src.common import *
import statsmodels.api as sm
import statsmodels.formula.api as smf
warnings.filterwarnings("ignore")

NB_ID = "07"
hourly = load("network_hourly")
signalling = load("signalling_hourly")
incidents = load("incidents")

# %% [markdown]
# ## Analysis
# ### 1. Procedure profile

# %%
p = signalling.groupby(["Procedure"]).agg(procedures=("Procedures", "sum"), ms=("Total Duration ms", "sum"), slow=("Slow Procedures", "sum"),
                                          p95_hourly_median=("P95 Duration ms", "median"))
p["avg_ms"] = p.ms / p.procedures
p["slow_rate"] = p.slow / p.procedures
kw = stats.kruskal(*[g["Total Duration ms"] / g.Procedures for _, g in signalling.groupby("Procedure")])
print(f"Kruskal-Wallis across procedures (hourly average duration): H = {kw.statistic:,.0f}, p {fmt_p(kw.pvalue)}")
p.round(3)

# %%
t = signalling.groupby("Tower").agg(procedures=("Procedures", "sum"), ms=("Total Duration ms", "sum"), slow=("Slow Procedures", "sum"))
t["avg_ms"], t["slow_rate"] = t.ms / t.procedures, t.slow / t.procedures
t.sort_values("avg_ms", ascending=False).round(3)

# %%
sj = signalling[signalling.Tower == "San Jose"].groupby("Date").agg(ms=("Total Duration ms", "sum"), n=("Procedures", "sum"), slow=("Slow Procedures", "sum"))
sj["avg_ms"] = sj.ms / sj.n
others = signalling[signalling.Tower != "San Jose"].groupby("Date").agg(ms=("Total Duration ms", "sum"), n=("Procedures", "sum"))
others["avg_ms"] = others.ms / others.n
fig, ax = plt.subplots(figsize=(10, 3.2))
ax.plot(others.index, others.avg_ms, color=LIGHT_GREY, lw=2)
ax.plot(sj.index, sj.avg_ms, color=RED, lw=2)
ax.annotate("San Jose", (sj.index[-1], sj.avg_ms.iloc[-1]), xytext=(4, 6), textcoords="offset points", fontsize=9)
ax.annotate("Other towers", (others.index[-1], others.avg_ms.iloc[-1]), xytext=(4, -10), textcoords="offset points", fontsize=9, color=MUTED)
ax.set_ylabel("Avg procedure duration (ms)")
date_axis(ax)
ax.set_title("Daily average signalling duration: the San Jose slowdown (24–25 Apr)")
save_fig(fig, NB_ID, "san_jose_signalling_slowdown")
plt.show()

# %% [markdown]
# ### 2. Tower-hour association with call failures

# %%
sig = signalling.groupby(["Tower", "Timestamp"]).agg(n=("Procedures", "sum"), ms=("Total Duration ms", "sum")).reset_index()
sig["avg_ms"] = sig.ms / sig.n
th = hourly.merge(sig[["Tower", "Timestamp", "avg_ms"]], on=["Tower", "Timestamp"])
th["drop_rate"], th["miss_rate"] = th.Dropped / th.Records, th.Missed / th.Records
th["load10"] = 10 * th.Records / th.groupby("Tower").Records.transform(lambda s: s.quantile(0.99))
th["ms100"] = th.avg_ms / 100
th["in_incident"] = False
for _, inc in incidents.iterrows():
    th.loc[(th.Tower == inc.Tower) & (th.Timestamp >= inc.Start.floor("h")) & (th.Timestamp <= inc.End), "in_incident"] = True

rho_all = stats.spearmanr(th.avg_ms, th.drop_rate)
rho_within = th.groupby("Tower").apply(lambda g: stats.spearmanr(g.avg_ms, g.drop_rate)[0])
print(f"Spearman rho, avg duration vs drop rate: {rho_all[0]:.3f} (p {fmt_p(rho_all[1])}); within towers {rho_within.min():.3f} to {rho_within.max():.3f}")

# %%
def glm(outcome, data):
    d = data.assign(fail=data[outcome], ok=data.Records - data[outcome])
    return smf.glm("fail + ok ~ ms100 + load10 + C(Tower) + C(Daypart)", data=d, family=sm.families.Binomial()).fit()

res = []
for outcome in ["Dropped", "Missed"]:
    for label, data in [("all tower-hours", th), ("excluding incidents", th[~th.in_incident])]:
        m = glm(outcome, data)
        res.append({"outcome": outcome, "fit": label, "odds_ratio_per_100ms": np.exp(m.params["ms100"]),
                    "ci_low": np.exp(m.conf_int().loc["ms100", 0]), "ci_high": np.exp(m.conf_int().loc["ms100", 1]),
                    "p": m.pvalues["ms100"], "load_or_per_10pp": np.exp(m.params["load10"])})
res = pd.DataFrame(res)
res.round(4)

# %%
th["ms_band"] = pd.qcut(th.avg_ms, 10, labels=False) + 1
band = th[~th.in_incident].groupby("ms_band").agg(ms=("avg_ms", "mean"), d=("Dropped", "sum"), m=("Missed", "sum"), n=("Records", "sum"))
band["drop_rate"], band["miss_rate"] = band.d / band.n, band.m / band.n
fig, ax = plt.subplots(figsize=(8, 3.4))
ax.plot(band.ms, band.drop_rate, color=RED, marker="o", ms=5)
ax.plot(band.ms, band.miss_rate, color=GREY, marker="o", ms=5)
ax.annotate("Drop rate", (band.ms.iloc[-1], band.drop_rate.iloc[-1]), xytext=(5, 0), textcoords="offset points", va="center", fontsize=9)
ax.annotate("Miss rate", (band.ms.iloc[-1], band.miss_rate.iloc[-1]), xytext=(5, 0), textcoords="offset points", va="center", fontsize=9, color=MUTED)
pct_axis(ax, decimals=1)
ax.set_xlabel("Average procedure duration in the tower-hour (ms), deciles")
ax.set_title("Call failure rates by signalling-duration decile (incident hours excluded)")
save_fig(fig, NB_ID, "failure_rate_by_signalling_decile")
plt.show()

# %% [markdown]
# ### 3. Key results and verdict

# %%
d_all = res[(res.outcome == "Dropped") & (res.fit == "all tower-hours")].iloc[0]
d_cln = res[(res.outcome == "Dropped") & (res.fit == "excluding incidents")].iloc[0]
m_cln = res[(res.outcome == "Missed") & (res.fit == "excluding incidents")].iloc[0]
pos = lambda r: r.odds_ratio_per_100ms > 1 and r.p < 0.05
key = {
    "slowest procedure (avg ms)": f"{p.avg_ms.idxmax()} {p.avg_ms.max():.0f} ms vs fastest {p.avg_ms.idxmin()} {p.avg_ms.min():.0f} ms",
    "San Jose incident daily avg (max) vs other towers": f"{sj.avg_ms.max():.0f} ms vs {others.avg_ms.median():.0f} ms",
    "drop OR per +100 ms (all)": f"{d_all.odds_ratio_per_100ms:.3f} [{d_all.ci_low:.3f}, {d_all.ci_high:.3f}] p {fmt_p(d_all.p)}",
    "drop OR per +100 ms (excl. incidents)": f"{d_cln.odds_ratio_per_100ms:.3f} [{d_cln.ci_low:.3f}, {d_cln.ci_high:.3f}] p {fmt_p(d_cln.p)}",
    "miss OR per +100 ms (excl. incidents)": f"{m_cln.odds_ratio_per_100ms:.3f} [{m_cln.ci_low:.3f}, {m_cln.ci_high:.3f}] p {fmt_p(m_cln.p)}",
    "drop rate, fastest vs slowest duration decile": f"{band.drop_rate.iloc[0]:.2%} -> {band.drop_rate.iloc[-1]:.2%}",
}
for k, v in key.items():
    print(f"{k:<52} {v}")
verdict = "Supported" if pos(d_all) and pos(d_cln) else ("Partly Supported" if (pos(d_all) or pos(d_cln) or pos(m_cln)) else "Rejected")
record_verdict("H8", "Signalling procedure duration (PCMD) is associated with dropped or missed calls.", verdict,
    f"Controlling for load, tower and daypart, each +100 ms of average procedure duration multiplies the odds of a drop by "
    f"{d_cln.odds_ratio_per_100ms:.3f} (95% CI {d_cln.ci_low:.3f}-{d_cln.ci_high:.3f}, incident hours excluded) and {d_all.odds_ratio_per_100ms:.3f} with them; "
    f"misses {m_cln.odds_ratio_per_100ms:.3f} (p {fmt_p(m_cln.p)}).",
    "Tower-hour (ecological) association; PCMD and CDR events share no key in the feed, so causation at call level is not shown. Simulated data.", NB_ID)

# %% [markdown]
# ## Conclusion
# The key-results cell above is the source of every figure quoted here.
# - Signalling latency moves with call failures at tower-hour level even after load, tower and daypart are controlled, so it is a useful early-warning signal.
# - The San Jose slowdown is obvious in PCMD while traffic volume is normal — only a latency detector can catch this kind of incident (notebook 06).
#
# ## Recommendations
# - Add average and P95 procedure duration to the reliability page and alert on signalling z-scores.
# - Ask for a shared call identifier between CDR and PCMD feeds so the link can be tested at call level.
