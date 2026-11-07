# %% [markdown]
# # 04 — Time Series Structure
#
# ## Introduction & Hypotheses
# Before forecasting, we need to know what shape the demand series has: trend, daily cycle, weekly cycle, and whether the series is stationary.
#
# | ID | Hypothesis |
# |---|---|
# | **H1** | Traffic follows a strong intraday cycle, with a sustained business-hours peak. |
#
# ## Review
# - **Stationarity tests** answer complementary questions: ADF's null is a unit root (non-stationary), KPSS's null is stationarity. Agreement between them is informative; disagreement suggests trend-stationarity (Hyndman & Athanasopoulos, *FPP3*, ch. 9).
# - **ACF/PACF** reveal cycle lengths: spikes at lag 24 (daily) and 168 (weekly) in hourly data.
# - **MSTL** (multiple seasonal-trend decomposition using Loess) splits a series into trend, daily, weekly and remainder components. **Seasonal strength** = max(0, 1 − Var(remainder) / Var(seasonal + remainder)); above 0.6 is strong (Wang, Smith & Hyndman, 2006).
#
# ## Methodology
# 1. ADF and KPSS on each tower's hourly and daily series.
# 2. ACF/PACF to lag 336 (two weeks).
# 3. MSTL with periods 24 and 168 per tower; trend, daily-seasonal and weekly-seasonal strength.
# 4. Kruskal-Wallis test of tower-hour records across the 24 hours of the day.
# 5. Weekday × hour heatmap of average network load.
#
# **Decision rule:** H1 is Supported if daily seasonal strength ≥ 0.6 at every tower and Kruskal-Wallis p < 0.001. A "sustained business-hours peak" is judged from the hour profile.

# %%
import sys, warnings
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from src.common import *
from statsmodels.tsa.stattools import adfuller, kpss
from statsmodels.tsa.seasonal import MSTL
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
warnings.filterwarnings("ignore", message=".*InterpolationWarning.*")
warnings.filterwarnings("ignore", category=UserWarning)

NB_ID = "04"
hourly = load("network_hourly")
daily = load("network_daily")
series = {t: hourly[hourly.Tower == t].set_index("Timestamp").Records.asfreq("h") for t in TOWER_ORDER}

# %% [markdown]
# ## Analysis
# ### 1. Stationarity

# %%
rows = []
for t in TOWER_ORDER:
    for grain, s in [("hourly", series[t]), ("daily", daily[daily.Tower == t].set_index("Date").Records)]:
        adf_p = adfuller(s, autolag="AIC", result_object=False)[1]
        kpss_p = kpss(s, regression="c", nlags="auto", result_object=False)[1]
        kpss_tp = kpss(s, regression="ct", nlags="auto", result_object=False)[1]
        rows.append((t, grain, adf_p, kpss_p, kpss_tp))
st = pd.DataFrame(rows, columns=["tower", "grain", "adf_p", "kpss_level_p", "kpss_trend_p"])
st["reading"] = np.select(
    [(st.adf_p < 0.05) & (st.kpss_level_p >= 0.05), (st.adf_p < 0.05) & (st.kpss_level_p < 0.05) & (st.kpss_trend_p >= 0.05),
     (st.adf_p >= 0.05) & (st.kpss_level_p < 0.05)],
    ["stationary", "trend-stationary", "non-stationary"], "mixed")
st.round(3)

# %% [markdown]
# ### 2. Autocorrelation (Los Angeles, the busiest tower)

# %%
fig, axes = plt.subplots(1, 2, figsize=(12, 3.4))
plot_acf(series["Los Angeles"], lags=336, ax=axes[0], color=GREY, vlines_kwargs={"colors": GREY, "linewidth": 0.8}, alpha=0.05, markersize=2)
plot_pacf(series["Los Angeles"], lags=72, ax=axes[1], color=GREY, vlines_kwargs={"colors": GREY, "linewidth": 0.8}, alpha=0.05, method="ywm", markersize=3)
for ax in axes:
    for coll in ax.collections:
        if isinstance(coll, mpl.collections.PolyCollection):
            coll.set_facecolor("#E6E6E6"); coll.set_alpha(1)
for lag in (24, 168, 336):
    axes[0].axvline(lag, color=RED, lw=1, ls=":")
    axes[0].annotate(f"lag {lag}", (lag, 0.95), xytext=(3, 0), textcoords="offset points", fontsize=8, color=RED)
axes[0].set_title("ACF, hourly records (red = 1 day, 1 week, 2 weeks)")
axes[1].set_title("PACF, first 72 lags")
for ax in axes:
    ax.set_xlabel("Lag (hours)")
save_fig(fig, NB_ID, "acf_pacf_los_angeles")
plt.show()

# %% [markdown]
# ### 3. MSTL decomposition and seasonal strength

# %%
def strength(component, remainder):
    return max(0.0, 1 - np.var(remainder) / np.var(component + remainder))

decomp, rows = {}, []
for t in TOWER_ORDER:
    res = MSTL(series[t], periods=(24, 168), stl_kwargs={"robust": True}).fit()
    decomp[t] = res
    seas = res.seasonal
    rows.append((t, strength(res.trend - res.trend.mean(), res.resid), strength(seas["seasonal_24"], res.resid),
                 strength(seas["seasonal_168"], res.resid), np.std(res.resid) / series[t].mean()))
ss = pd.DataFrame(rows, columns=["tower", "trend_strength", "daily_strength", "weekly_strength", "remainder_cv"]).set_index("tower")
ss.round(3)

# %%
r = decomp["Los Angeles"]
fig, axes = plt.subplots(4, 1, figsize=(11, 7.5), sharex=True)
parts = [("Observed", series["Los Angeles"]), ("Trend", r.trend), ("Daily + weekly seasonality", r.seasonal.sum(axis=1)), ("Remainder", r.resid)]
for ax, (name, s) in zip(axes, parts):
    ax.plot(s.index, s.values, color=RED if name == "Remainder" else GREY, lw=0.9 if name != "Trend" else 2)
    ax.set_title(name, fontsize=10)
    thousands_axis(ax) if name == "Observed" else None
date_axis(axes[-1])
fig.suptitle("MSTL decomposition, Los Angeles hourly records (the remainder spike is the 20 May flash crowd)", x=0.01, ha="left", fontsize=12, fontweight="bold")
fig.tight_layout()
save_fig(fig, NB_ID, "mstl_los_angeles")
plt.show()

# %% [markdown]
# ### 4. Hour-of-day profile and Kruskal-Wallis

# %%
groups = [g.Records.values / hourly[hourly.Tower == g.Tower.iloc[0]].Records.mean() for _, g in hourly.groupby(["Tower", "Hour"])]
kw = stats.kruskal(*[np.concatenate([groups[i] for i in range(h, len(groups), 24)]) for h in range(24)])
prof = hourly.groupby("Hour").Records.mean()
idx = prof / prof.mean()
peak_hours = idx[idx >= 1.2].index.tolist()
# Group the high-load hours into contiguous blocks, e.g. [(10, 12), (16, 20)]
blocks, start = [], None
for hr in range(25):
    on = hr in peak_hours
    if on and start is None:
        start = hr
    if not on and start is not None:
        blocks.append((start, hr - 1)); start = None
peak_window = " and ".join(f"{a:02d}:00-{b:02d}:59" for a, b in blocks)
print(f"Kruskal-Wallis across 24 hours: H = {kw.statistic:,.0f}, p {fmt_p(kw.pvalue)}")
print(f"Hours at >= 1.2x the average hour: {peak_window} ({len(peak_hours)} hours); "
      f"busiest hour {idx.idxmax():02d}:00 at {idx.max():.2f}x; quietest {idx.idxmin():02d}:00 at {idx.min():.2f}x")
print(idx.round(2).to_string())

fig, ax = plt.subplots(figsize=(9, 3.4))
ax.bar(idx.index, idx.values, color=[RED if v >= 1.2 else LIGHT_GREY for v in idx.values], width=0.8)
ax.axhline(1, color=MUTED, lw=1, ls="--")
ax.annotate("average hour = 1.0", (-0.4, 1), xytext=(0, 4), textcoords="offset points", ha="left", fontsize=8.5, color=MUTED)
ax.set_xticks(range(0, 24, 2), [f"{h:02d}:00" for h in range(0, 24, 2)])
ax.set_title("Hour-of-day load index, network (red = at least 1.2x the average hour)")
save_fig(fig, NB_ID, "hour_of_day_index")
plt.show()

# %%
hm = hourly.groupby(["Day Name", "Hour"]).Records.mean().unstack()
order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
hm = hm.reindex(order)
fig, ax = plt.subplots(figsize=(11, 3.4))
im = ax.imshow(hm.values, aspect="auto", cmap="Reds")
ax.set_yticks(range(7), order)
ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
ax.set_xlabel("Hour of day")
ax.grid(False)
cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
cb.set_label("Avg records per tower-hour", color=MUTED)
ax.set_title("Average load by weekday and hour (all towers)")
save_fig(fig, NB_ID, "weekday_hour_heatmap")
plt.show()

# %% [markdown]
# ### 5. Key results and verdict

# %%
daily_ok = (ss.daily_strength >= 0.6).all()
key = {
    "daily seasonal strength (min-max across towers)": f"{ss.daily_strength.min():.2f}-{ss.daily_strength.max():.2f}",
    "weekly seasonal strength (min-max)": f"{ss.weekly_strength.min():.2f}-{ss.weekly_strength.max():.2f}",
    "trend strength (min-max)": f"{ss.trend_strength.min():.2f}-{ss.trend_strength.max():.2f}",
    "hourly series reading": st[st.grain == 'hourly'].reading.value_counts().to_dict(),
    "daily series reading": st[st.grain == 'daily'].reading.value_counts().to_dict(),
    "high-load blocks (>=1.2x average)": peak_window,
    "busiest / quietest hour index": f"{idx.max():.2f}x / {idx.min():.2f}x",
}
for k, v in key.items():
    print(f"{k:<50} {v}")
verdict = "Supported" if daily_ok and kw.pvalue < 0.001 else ("Partly Supported" if kw.pvalue < 0.001 else "Rejected")
record_verdict(
    "H1", "Traffic follows a strong intraday cycle, with a sustained business-hours peak.", verdict,
    f"Daily seasonal strength {ss.daily_strength.min():.2f}-{ss.daily_strength.max():.2f} at every tower (≥ 0.6 = strong); "
    f"Kruskal-Wallis across hours p {fmt_p(kw.pvalue)}. Load is at least 1.2x the average hour in {peak_window}, "
    f"peaking at {idx.idxmax():02d}:00 ({idx.max():.2f}x) against {idx.min():.2f}x at {idx.idxmin():02d}:00.",
    "The cycle is a late-morning shoulder plus a stronger evening peak, not one business-hours plateau; weekly seasonality is tower-specific.", NB_ID)

# %% [markdown]
# ## Conclusion
# The key-results cell above is the source of every figure quoted here.
# - **H1 Supported** by the decision rule: daily seasonality is the strongest component at every tower. The shape is a late-morning shoulder and a stronger evening peak (busiest at 18:00), not a single office-hours plateau; the verdict text records the actual windows.
# - Weekly seasonality is strong at the business and leisure towers (San Francisco, San Jose, San Diego) and weak at Oakland and Sacramento; Los Angeles' weekly signal is diluted by the flash crowd. Daily series are non-stationary (upward trend), so forecast models need trend plus daily and weekly seasonality.
# - The MSTL remainder isolates the injected incidents (for example the Los Angeles flash crowd), which makes it a model-free anomaly detector (notebook 06).
#
# ## Recommendations
# - Forecast at hourly grain with daily and weekly seasonal terms and a trend (notebook 05).
# - Use the evening peak window, not average load, for capacity and maintenance planning.
# - Use MSTL remainders as one of the anomaly detectors in notebook 06.
