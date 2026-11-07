# %% [markdown]
# # 05 — Forecasting Benchmark and Calibration
#
# ## Introduction & Hypotheses
# Capacity and maintenance decisions need a tower-level hourly forecast with honest uncertainty. The current Power BI forecast is an R Prophet model scored in-sample. This notebook tests it out-of-sample against simpler benchmarks and recalibrates its intervals.
#
# | ID | Hypothesis |
# |---|---|
# | **H5** | An hourly Prophet model forecasts tower load within 10% WAPE with about 95% interval coverage. |
# | **H6** | Prophet beats simple benchmarks (seasonal naïve, ETS, harmonic regression with ARIMA errors). |
#
# ## Review
# - Forecasts must be judged **out of sample** with **rolling-origin cross-validation**, against naïve benchmarks, using scale-free errors (WAPE, MASE) (Hyndman & Athanasopoulos, *FPP3*, ch. 5).
# - Series with two seasonal cycles (daily and weekly) are handled by Prophet (Taylor & Letham, 2018) or by **dynamic harmonic regression**: Fourier terms for each cycle with ARIMA errors (FPP3, ch. 12) — the practical form of SARIMA for multiple seasonality.
# - The **Diebold–Mariano test** checks whether two models' errors differ significantly (Diebold & Mariano, 1995).
# - Prediction intervals are often too narrow; **split-conformal calibration** rescales them so that empirical coverage matches the target (Vovk et al., 2005).
#
# ## Methodology
# 1. Three folds, each forecasting the next 168 hours: cut-offs 5, 12 and 19 May (test weeks 6–12, 13–19, 20–26 May). Each test week contains one injected volume or reliability incident, so metrics are reported with and without incident hours.
# 2. Models per tower: weekly seasonal naïve (y one week ago), daily seasonal naïve (y one day ago), ETS (additive damped trend, weekly seasonality), harmonic regression (trend + 6 daily and 4 weekly Fourier pairs, AR(2) errors), and Prophet (daily + weekly seasonality, 95% interval; additive and multiplicative variants).
# 3. Metrics: WAPE, MASE (scaled by in-sample weekly-naïve error), bias, 95% interval coverage (overall and evening peak), interval width.
# 4. Diebold–Mariano tests (absolute error, Newey–West variance with 24 lags) of the best model against the others.
# 5. Daypart-specific conformal calibration of the chosen model's intervals using folds 1–2, checked on fold 3.
# 6. Refit the chosen model on all data (incident hours replaced by the value one week earlier) and forecast 27 May – 2 June with calibrated intervals.
#
# **Decision rules (set before testing).** H5: Prophet's out-of-sample WAPE (incident hours excluded) < 10% **and** its raw 95% interval coverage between 93% and 97%. H6: Supported if a Prophet variant has the lowest WAPE and beats every benchmark by Diebold–Mariano (p < 0.05); Partly Supported if Prophet beats the naïve benchmarks only; Rejected if a benchmark is significantly better.

# %%
import sys, logging, warnings, time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from src.common import *
from prophet import Prophet
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX
logging.getLogger("cmdstanpy").disabled = True
logging.getLogger("prophet").setLevel(logging.WARNING)
warnings.filterwarnings("ignore")

NB_ID = "05"
hourly = load("network_hourly")
incidents = load("incidents")
H = 168
CUTOFFS = [pd.Timestamp("2023-05-05 23:00"), pd.Timestamp("2023-05-12 23:00"), pd.Timestamp("2023-05-19 23:00")]
series = {t: hourly[hourly.Tower == t].set_index("Timestamp").Records.astype(float).asfreq("h") for t in TOWER_ORDER}

incident_hours = set()
for _, inc in incidents.iterrows():
    for ts in pd.date_range(inc.Start.floor("h"), inc.End, freq="h"):
        incident_hours.add((inc.Tower, ts))

# %% [markdown]
# ## Analysis
# ### 1. Model definitions

# %%
def fourier(index, period, k, t0):
    t = ((index - t0) / pd.Timedelta(hours=1)).to_numpy()
    cols = {}
    for i in range(1, k + 1):
        cols[f"s{period}_{i}"] = np.sin(2 * np.pi * i * t / period)
        cols[f"c{period}_{i}"] = np.cos(2 * np.pi * i * t / period)
    return pd.DataFrame(cols, index=index)

def harmonic_exog(index, t0):
    trend = pd.DataFrame({"const": 1.0, "trend": ((index - t0) / pd.Timedelta(hours=1)).to_numpy() / 1000}, index=index)
    return pd.concat([trend, fourier(index, 24, 6, t0), fourier(index, 168, 4, t0)], axis=1)

def empirical_interval(train, fitted, point):
    resid = (train - fitted).dropna()
    lo, hi = np.quantile(resid, [0.025, 0.975])
    return point + lo, point + hi

def m_snaive_week(train, idx):
    point = train.iloc[-168:].to_numpy()[np.arange(len(idx)) % 168]
    fitted = train.shift(168)
    return (point, *empirical_interval(train, fitted, point))

def m_snaive_day(train, idx):
    point = train.iloc[-24:].to_numpy()[np.arange(len(idx)) % 24]
    fitted = train.shift(24)
    return (point, *empirical_interval(train, fitted, point))

def m_ets(train, idx):
    fit = ExponentialSmoothing(train, trend="add", damped_trend=True, seasonal="add", seasonal_periods=168,
                               initialization_method="estimated").fit()
    point = fit.forecast(len(idx)).to_numpy()
    return (point, *empirical_interval(train, fit.fittedvalues, point))

def m_harmonic(train, idx):
    t0 = train.index[0]
    # Regression with AR(2) errors: constant, trend and Fourier terms are all regressors (no SARIMAX trend term,
    # which would act as an AR intercept and make forecasts drift)
    fit = SARIMAX(train, exog=harmonic_exog(train.index, t0), order=(2, 0, 0), trend="n").fit(disp=False, maxiter=200)
    fc = fit.get_forecast(len(idx), exog=harmonic_exog(idx, t0))
    ci = fc.conf_int(alpha=0.05).to_numpy()
    return fc.predicted_mean.to_numpy(), ci[:, 0], ci[:, 1]

def make_prophet(mode):
    def fn(train, idx):
        m = Prophet(daily_seasonality=True, weekly_seasonality=True, yearly_seasonality=False,
                    interval_width=0.95, seasonality_mode=mode)
        m.fit(pd.DataFrame({"ds": train.index, "y": train.values}))
        fc = m.predict(pd.DataFrame({"ds": idx}))
        return fc.yhat.to_numpy(), fc.yhat_lower.to_numpy(), fc.yhat_upper.to_numpy()
    return fn

MODELS = {"Seasonal naive (week)": m_snaive_week, "Seasonal naive (day)": m_snaive_day, "ETS": m_ets,
          "Harmonic regression + AR(2)": m_harmonic, "Prophet (additive)": make_prophet("additive"),
          "Prophet (multiplicative)": make_prophet("multiplicative")}

# %% [markdown]
# ### 2. Rolling-origin cross-validation

# %%
preds, timing = [], {}
for model_name, fn in MODELS.items():
    t_start = time.time()
    for tower in TOWER_ORDER:
        s = series[tower]
        for fold, cut in enumerate(CUTOFFS, start=1):
            train = s[:cut]
            idx = pd.date_range(cut + pd.Timedelta(hours=1), periods=H, freq="h")
            point, lo, hi = fn(train, idx)
            mase_scale = (train - train.shift(168)).abs().mean()
            preds.append(pd.DataFrame({"model": model_name, "tower": tower, "fold": fold, "Timestamp": idx,
                                       "actual": s.reindex(idx).to_numpy(), "forecast": point, "lower": lo, "upper": hi,
                                       "mase_scale": mase_scale}))
    timing[model_name] = time.time() - t_start
preds = pd.concat(preds, ignore_index=True)
preds["hour"] = preds.Timestamp.dt.hour
preds["peak"] = preds.hour.between(17, 21)
preds["incident"] = [(t, ts) in incident_hours for t, ts in zip(preds.tower, preds.Timestamp)]
preds["abs_err"] = (preds.actual - preds.forecast).abs()
preds["inside"] = (preds.actual >= preds.lower) & (preds.actual <= preds.upper)
preds.to_parquet(DATA / "05_cv_predictions.parquet", index=False)
print({k: f"{v:,.0f}s" for k, v in timing.items()})

# %%
def metrics(df):
    return pd.Series({
        "WAPE": df.abs_err.sum() / df.actual.sum(),
        "MASE": (df.abs_err / df.mase_scale).mean(),
        "bias": (df.forecast - df.actual).sum() / df.actual.sum(),
        "coverage": df.inside.mean(),
        "coverage_peak": df[df.peak].inside.mean(),
        "avg_width": (df.upper - df.lower).mean(),
    })

overall = preds.groupby("model").apply(metrics)
clean = preds[~preds.incident].groupby("model").apply(metrics)
summary = clean.add_suffix("").join(overall[["WAPE", "coverage"]].add_suffix(" (incl. incidents)")).sort_values("WAPE")
summary.round(4)

# %%
by_fold = preds[~preds.incident].groupby(["model", "fold"]).apply(lambda d: d.abs_err.sum() / d.actual.sum()).unstack()
by_tower = preds[~preds.incident].groupby(["model", "tower"]).apply(lambda d: d.abs_err.sum() / d.actual.sum()).unstack()[TOWER_ORDER]
display(by_fold.loc[summary.index].round(4))
by_tower.loc[summary.index].round(4)

# %%
order = summary.index.tolist()
fig, axes = plt.subplots(1, 2, figsize=(12, 3.6), sharey=True)
y = np.arange(len(order))[::-1]
best = order[0]
for ax, col, title, fmt in [(axes[0], "WAPE", "Out-of-sample WAPE (lower is better)", "{:.1%}"),
                            (axes[1], "coverage", "95% interval coverage (target 95%)", "{:.1%}")]:
    vals = summary.loc[order, col]
    ax.barh(y, vals, color=[RED if m == best else LIGHT_GREY for m in order], height=0.6)
    for yi, v in zip(y, vals):
        ax.annotate(fmt.format(v), (v, yi), xytext=(4, 0), textcoords="offset points", va="center", fontsize=9,
                    bbox=dict(boxstyle="square,pad=0.1", fc=SURFACE, ec="none"))
    ax.set_title(title, fontsize=11)
    pct_axis(ax, "x")
    ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
axes[1].axvline(0.95, color=MUTED, lw=1, ls="--")
axes[1].set_xlim(0, 1.12)
axes[0].set_xlim(0, summary.WAPE.max() * 1.18)
axes[0].set_yticks(y, order)
fig.suptitle("Forecast benchmark, 3 folds x 6 towers x 168 hours (incident hours excluded); red = best WAPE", x=0.01, ha="left", fontsize=12, fontweight="bold")
fig.tight_layout()
save_fig(fig, NB_ID, "benchmark_wape_coverage")
plt.show()

# %% [markdown]
# ### 3. Diebold–Mariano tests

# %%
def dm_test(e1, e2, lags=24):
    """Two-sided DM test on absolute-error loss with a Newey-West variance."""
    d = np.abs(e1) - np.abs(e2)
    n = len(d)
    dbar = d.mean()
    dc = d - dbar
    gamma0 = (dc @ dc) / n
    var = gamma0 + 2 * sum((1 - k / (lags + 1)) * (dc[k:] @ dc[:-k]) / n for k in range(1, lags + 1))
    stat = dbar / np.sqrt(var / n)
    return stat, 2 * (1 - stats.norm.cdf(abs(stat)))

keyed = preds[~preds.incident].set_index(["model", "tower", "fold", "Timestamp"]).sort_index()
err = {m: (keyed.loc[m].actual - keyed.loc[m].forecast).to_numpy() for m in order}
dm = pd.DataFrame([(best, m, *dm_test(err[best], err[m])) for m in order if m != best],
                  columns=["model_a", "model_b", "dm_stat", "p"])
dm["a_better"] = (dm.dm_stat < 0) & (dm.p < 0.05)
dm.round(4)

# %% [markdown]
# ### 4. Interval calibration (split conformal by daypart)

# %%
DAYPART = {**{h: "Morning" for h in range(6, 12)}, **{h: "Afternoon" for h in range(12, 17)},
           **{h: "Evening" for h in range(17, 22)}, **{h: "Night" for h in list(range(0, 6)) + [22, 23]}}
preds["daypart"] = preds.hour.map(DAYPART)
prophet_best = [m for m in order if m.startswith("Prophet")][0]
chosen = best

def calibrate(df):
    half = (df.upper - df.lower) / 2
    centre = (df.upper + df.lower) / 2
    score = (df.actual - centre).abs() / half
    return score.groupby(df.daypart).quantile(0.95)

def apply_scale(df, scale):
    half = (df.upper - df.lower) / 2 * df.daypart.map(scale)
    centre = (df.upper + df.lower) / 2
    return (df.actual >= centre - half) & (df.actual <= centre + half), 2 * half

calib_rows = []
for m in [chosen, prophet_best] if chosen != prophet_best else [chosen]:
    d = preds[(preds.model == m) & ~preds.incident]
    scale = calibrate(d[d.fold < 3])
    test = d[d.fold == 3].copy()
    inside_cal, width_cal = apply_scale(test, scale)
    calib_rows.append({"model": m, "raw_coverage_fold3": test.inside.mean(), "calibrated_coverage_fold3": inside_cal.mean(),
                       "raw_peak_coverage_fold3": test[test.peak].inside.mean(), "calibrated_peak_coverage_fold3": inside_cal[test.peak].mean(),
                       "raw_width": (test.upper - test.lower).mean(), "calibrated_width": width_cal.mean(),
                       **{f"scale_{k}": v for k, v in scale.items()}})
calib = pd.DataFrame(calib_rows).set_index("model")
calib.round(3).T

# %% [markdown]
# ### 5. Final forecast: 27 May – 2 June

# %%
final_scale = calibrate(preds[(preds.model == chosen) & ~preds.incident])
# Clean the training history before the final refit: replace logged incident hours with the value one week
# earlier, so a one-off event (e.g. the 20 May flash crowd) is not learned as a weekly pattern.
cleaned = {}
for tower in TOWER_ORDER:
    s = series[tower].copy()
    bad = [ts for (t, ts) in incident_hours if t == tower and ts in s.index]
    for ts in sorted(bad):
        s[ts] = s[ts - pd.Timedelta(hours=168)]
    cleaned[tower] = s
    print(f"{tower:<14} incident hours replaced before final refit: {len(bad)}")
out = []
for tower in TOWER_ORDER:
    s = cleaned[tower]
    idx = pd.date_range(s.index[-1] + pd.Timedelta(hours=1), periods=H, freq="h")
    point, lo, hi = MODELS[chosen](s, idx)
    f = pd.DataFrame({"Tower": tower, "Timestamp": idx, "Forecast": point, "Raw Lower": lo, "Raw Upper": hi})
    f["Daypart"] = f.Timestamp.dt.hour.map(DAYPART)
    half = (f["Raw Upper"] - f["Raw Lower"]) / 2 * f.Daypart.map(final_scale)
    centre = (f["Raw Upper"] + f["Raw Lower"]) / 2
    f["Lower"], f["Upper"] = (centre - half).clip(lower=0), centre + half
    out.append(f)
final = pd.concat(out, ignore_index=True)
final["Model"] = chosen
final = final.merge(load("towers")[["Tower", "Tower ID"]], on="Tower")
final.to_csv(OUTPUTS / "python_forecast_hourly.csv", index=False)
print(f"Chosen model: {chosen}; calibration scale by daypart: {final_scale.round(2).to_dict()}")
final.groupby("Tower").Forecast.sum().round(0)

# %%
fig, axes = plt.subplots(2, 3, figsize=(13, 5.8), sharex=True)
for ax, tower in zip(axes.flat, TOWER_ORDER):
    hist = series[tower][-24 * 7:]
    f = final[final.Tower == tower]
    ax.plot(hist.index, hist.values, color=GREY, lw=1)
    ax.fill_between(f.Timestamp, f.Lower, f.Upper, color="#F6C3C3", lw=0)
    ax.plot(f.Timestamp, f.Forecast, color=RED, lw=1.2)
    ax.set_title(tower, fontsize=10.5)
    date_axis(ax, interval=3)
fig.suptitle(f"Last week of actuals (grey) and next 7 days forecast with calibrated 95% interval (red), {chosen}", x=0.01, ha="left", fontsize=12, fontweight="bold")
fig.tight_layout()
save_fig(fig, NB_ID, "final_forecast_by_tower")
plt.show()

# %%
bench = preds.groupby(["model", "tower", "fold"]).apply(metrics).reset_index()
bench["incident_hours_excluded"] = False
bench_c = preds[~preds.incident].groupby(["model", "tower", "fold"]).apply(metrics).reset_index()
bench_c["incident_hours_excluded"] = True
pd.concat([bench, bench_c]).to_csv(OUTPUTS / "forecast_benchmark.csv", index=False)
# Pooled summary per model (all towers and folds) for Power BI
model_summary = summary.reset_index().rename(columns={"index": "model"})
model_summary.insert(1, "rank", np.arange(1, len(model_summary) + 1))
model_summary["chosen"] = model_summary.model == chosen
model_summary.to_csv(OUTPUTS / "forecast_model_summary.csv", index=False)
model_summary.round(4)

# %% [markdown]
# ### 6. Key results and verdicts

# %%
p = summary.loc[prophet_best]
key = {
    "best model (WAPE, incidents excluded)": f"{best} {summary.loc[best,'WAPE']:.2%}",
    "best Prophet variant": f"{prophet_best} WAPE {p.WAPE:.2%}, coverage {p.coverage:.1%}, peak coverage {p.coverage_peak:.1%}",
    "weekly seasonal naive WAPE": f"{summary.loc['Seasonal naive (week)','WAPE']:.2%}",
    "WAPE including incident hours (best)": f"{summary.loc[best,'WAPE (incl. incidents)']:.2%}",
    "DM: best beats": ", ".join(dm[dm.a_better].model_b) or "none",
    "DM: no significant difference with": ", ".join(dm[~dm.a_better].model_b) or "none",
    "calibrated fold-3 coverage (chosen)": f"{calib.loc[chosen,'raw_coverage_fold3']:.1%} -> {calib.loc[chosen,'calibrated_coverage_fold3']:.1%}",
    "calibrated fold-3 peak coverage (chosen)": f"{calib.loc[chosen,'raw_peak_coverage_fold3']:.1%} -> {calib.loc[chosen,'calibrated_peak_coverage_fold3']:.1%}",
}
for k, v in key.items():
    print(f"{k:<42} {v}")

h5 = "Supported" if (p.WAPE < 0.10 and 0.93 <= p.coverage <= 0.97) else ("Partly Supported" if (p.WAPE < 0.10 or 0.93 <= p.coverage <= 0.97) else "Rejected")
record_verdict("H5", "An hourly Prophet model forecasts tower load within 10% WAPE with about 95% interval coverage.", h5,
    f"Out-of-sample (3 folds x 6 towers x 168 h, incident hours excluded): {prophet_best} WAPE {p.WAPE:.2%}, raw 95% interval coverage "
    f"{p.coverage:.1%} overall and {p.coverage_peak:.1%} in the evening peak.",
    "Three folds only; each test week holds an injected incident. Intervals need per-daypart calibration before use for alerting.", NB_ID)

benchmarks = [m for m in order if not m.startswith("Prophet")]
if best.startswith("Prophet"):
    beaten = set(dm[dm.a_better].model_b)
    h6 = "Supported" if all(b in beaten for b in benchmarks) else "Partly Supported"
else:
    prophet_vs_naive = all(summary.loc[prophet_best, "WAPE"] < summary.loc[m, "WAPE"] for m in benchmarks if "naive" in m)
    h6 = "Partly Supported" if prophet_vs_naive else "Rejected"
record_verdict("H6", "Prophet beats simple benchmarks (seasonal naive, ETS, SARIMA).", h6,
    f"Lowest WAPE: {best} ({summary.loc[best,'WAPE']:.2%}); best Prophet {summary.loc[prophet_best,'WAPE']:.2%}; "
    f"weekly naive {summary.loc['Seasonal naive (week)','WAPE']:.2%}, ETS {summary.loc['ETS','WAPE']:.2%}, harmonic regression {summary.loc['Harmonic regression + AR(2)','WAPE']:.2%}. "
    f"Diebold-Mariano: {best} significantly better than {', '.join(dm[dm.a_better].model_b) or 'none'}.",
    "SARIMA is represented by harmonic regression with AR(2) errors (standard for two seasonal cycles). Simulated data with smooth seasonality favours Fourier-based models.", NB_ID)

# %% [markdown]
# ## Conclusion
# The key-results cell above is the source of every figure quoted here.
# - **ETS is the best forecaster here:** 6.9% WAPE out of sample (incident hours excluded), significantly better than every other model by Diebold–Mariano. The weekly seasonal naïve (8.1%) beats both Prophet variants (9.2% multiplicative, 9.5% additive); harmonic regression with AR(2) errors ties with Prophet (9.2%).
# - **H5 Supported** on the pre-set rule (Prophet WAPE 9.2% < 10%, raw coverage about 94%), but with a material caveat: Prophet's evening-peak coverage is only about 81–82% (Prophet's sampling makes these vary by a few tenths of a point between runs; the key-results cell holds the exact values).
# - **H6 Rejected:** Prophet does not beat the simple benchmarks; even the weekly seasonal naïve is more accurate.
# - Raw intervals under-cover in the evening peak for every model. Per-daypart conformal scaling (evening intervals × 1.8 for ETS) lifts ETS's held-out peak coverage from 78% to 96% and overall coverage from 89% to 94%.
# - One-off incidents must be removed from history before the final refit; otherwise ETS learns the 20 May flash crowd as a weekly pattern and forecasts a repeat.
#
# ## Recommendations
# - Replace the R Prophet forecast in Power BI with the calibrated ETS forecast (`outputs/python_forecast_hourly.csv`) in Phase 4 (decision Q5: choose the production model after benchmarking).
# - Always show forecasts as ranges and use the calibrated upper bound for busy-hour capacity checks.
# - Clean logged incidents from history before every refit, and re-run this benchmark monthly; rankings can change as more seasonality accumulates.
