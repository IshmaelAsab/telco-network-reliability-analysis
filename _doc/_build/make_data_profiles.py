"""Profile every dataset behind the report: facts, a sample, and one chart each.

Reads the clean parquet layer (_PythonNotebook/data), the gold CSVs and the Python outputs, so
every number in the 'About the data' pages comes from the files. Writes ds_images/data/*.png and
data_profiles.json. Usage (project root): .venv/Scripts/python _doc/_build/make_data_profiles.py
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "_PythonNotebook" / "src"))
from common import GREY, INK, LIGHT_GREY, RED, TOWER_COLOURS, date_axis, pct_axis, thousands_axis  # noqa: E402

DATA = ROOT / "_PythonNotebook" / "data"
OUT = ROOT / "_PythonNotebook" / "outputs"
GOLD = ROOT / "data" / "gold"
IMG = HERE / "ds_images" / "data"
IMG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"figure.dpi": 110, "font.size": 9.5, "axes.titlesize": 11})
profiles = {}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(IMG / f"{name}.png", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return f"ds_images/data/{name}.png"


def sample(df, cols, n=4):
    s = df[cols].head(n).copy()
    for c in s.columns:
        if pd.api.types.is_datetime64_any_dtype(s[c]):
            s[c] = s[c].dt.strftime("%Y-%m-%d %H:%M")
        elif s[c].dtype.kind == "f":
            s[c] = s[c].round(3)
    return {"columns": cols, "rows": s.astype(str).values.tolist()}


def period(df, col="Timestamp"):
    return f"{df[col].min():%d %b %Y} to {df[col].max():%d %b %Y}"


def tower_lines(ax, df, x, y):
    for t in sorted(df.Tower.unique()):
        d = df[df.Tower == t]
        ax.plot(d[x], d[y], color=TOWER_COLOURS[t], lw=1.6, label=t)
    ax.legend(ncol=6, fontsize=7.5, loc="upper left", bbox_to_anchor=(0, 1.18), frameon=False)


# ------------------------------------------------------------------ gold: network minute
m = pd.read_parquet(DATA / "network_minute.parquet")
calendar_minutes = m.Date.nunique() * 1440 * m["Tower ID"].nunique()
by_min = m.groupby("Time Key").Records.sum() / (m.Date.nunique() * m["Tower ID"].nunique())
fig, ax = plt.subplots(figsize=(7.2, 2.4))
ax.plot(by_min.index / 60, by_min.values, color=RED, lw=1)
ax.set_title("Average records per tower-minute by time of day", loc="left")
ax.set_xlabel("Hour of day"); ax.set_xlim(0, 24); ax.set_xticks(range(0, 25, 3))
profiles["Network Minute"] = {
    "file": "cdr_stream_minute_gold.csv", "grain": "Tower x minute (rows only for minutes with events)",
    "rows": len(m), "columns": len(pd.read_csv(GOLD / "cdr_stream_minute_gold.csv", nrows=1).columns), "period": period(m),
    "facts": [f"{len(m):,} rows cover {len(m) / calendar_minutes:.0%} of the {calendar_minutes:,} tower-minutes; empty minutes have no row.",
              f"Busiest single tower-minute: {m.Records.max():,} records; median non-empty minute: {m.Records.median():.0f}.",
              f"Records total {m.Records.sum():,}, identical to the hour and day tables (reconciled in notebook 01)."],
    "use": "Busy-minute and per-minute KPIs (Avg Records per Minute, Busy Minute Records); divides by calendar minutes so gaps count as zero.",
    "chart": save(fig, "network_minute"), "sample": sample(m, ["Timestamp", "Tower", "Answered", "Dropped", "Missed", "Records"])}

# ------------------------------------------------------------------ gold: network hourly
h = pd.read_parquet(DATA / "network_hourly.parquet")
daily = h.groupby("Date")[["Records", "Dropped"]].sum()
fig, ax = plt.subplots(figsize=(7.2, 2.4))
ax.plot(daily.index, daily.Records, color=GREY, lw=1.6)
ax.set_title("Daily network records (all towers)", loc="left"); thousands_axis(ax); date_axis(ax)
profiles["Network Hourly"] = {
    "file": "cdr_stream_hour_gold.csv", "grain": "Tower x hour (complete: every tower-hour has a row)",
    "rows": len(h), "columns": len(pd.read_csv(GOLD / "cdr_stream_hour_gold.csv", nrows=1).columns), "period": period(h),
    "facts": [f"{h['Tower ID'].nunique()} towers x {h.Date.nunique()} days x 24 hours = {len(h):,} rows, no gaps.",
              f"{h.Records.sum():,} CDR events: {h.Calls.sum():,} calls and {h.Texts.sum():,} texts; {h.Dropped.sum():,} dropped, {h.Missed.sum():,} missed.",
              f"Daily volume grew from {daily.Records.iloc[:7].mean():,.0f} a day in the first week to {daily.Records.iloc[-7:].mean():,.0f} in the last."],
    "use": "Main reliability and traffic fact: drop, miss and answer rates, time intelligence, tower ranking, load-adjusted gap.",
    "chart": save(fig, "network_hourly"), "sample": sample(h, ["Timestamp", "Tower", "Calls", "Texts", "Dropped", "Records"])}

# ------------------------------------------------------------------ gold: network daily
d = pd.read_parquet(DATA / "network_daily.parquet")
fig, ax = plt.subplots(figsize=(7.2, 2.6))
tower_lines(ax, d, "Date", "Records"); thousands_axis(ax); date_axis(ax)
ax.set_title("Daily records by tower", loc="left", pad=22)
wk = d.assign(we=d["Day Type"] == "Weekend").groupby(["Tower", "we"]).Records.mean().unstack()
profiles["Network Daily"] = {
    "file": "cdr_stream_day_gold.csv", "grain": "Tower x day",
    "rows": len(d), "columns": len(pd.read_csv(GOLD / "cdr_stream_day_gold.csv", nrows=1).columns), "period": f"{d.Date.min():%d %b %Y} to {d.Date.max():%d %b %Y}",
    "facts": [f"{len(d)} rows ({d.Tower.nunique()} towers x {d.Date.nunique()} days); also the source of tower location (city, county, latitude, longitude).",
              "Weekend vs weekday volume: " + "; ".join(f"{t} {wk.loc[t, True] / wk.loc[t, False] - 1:+.0%}" for t in wk.index) + "."],
    "use": "Daily trend visuals, the Tower dimension (location for the map) and weekday/weekend comparisons.",
    "chart": save(fig, "network_daily"), "sample": sample(d, ["Date", "Tower", "Day Name", "Day Type", "Records"])}

# ------------------------------------------------------------------ gold: call outcomes (status x type)
c = pd.read_parquet(DATA / "call_outcomes_hourly.parquet")
mix = c.groupby(["Service Type", "Status"]).Records.sum().unstack()
share = mix.div(mix.sum(axis=1), axis=0)
fig, ax = plt.subplots(figsize=(7.2, 1.9))
left = np.zeros(len(share))
for s, col in zip(["Answered", "Dropped", "Missed"], [LIGHT_GREY, RED, GREY]):
    ax.barh(share.index, share[s], left=left, color=col, label=s, height=0.55)
    for i, v in enumerate(share[s]):
        if s == "Answered":
            ax.text(v / 2, i, f"Answered {v:.1%}", ha="center", va="center", fontsize=8.5, color=INK)
    left += share[s].values
for i, t in enumerate(share.index):
    ax.text(1.01, i, f"Dropped {share.loc[t, 'Dropped']:.1%}\nMissed {share.loc[t, 'Missed']:.1%}", va="center", fontsize=8)
ax.set_xlim(0, 1); pct_axis(ax, "x"); ax.legend(ncol=3, fontsize=8, loc="upper left", bbox_to_anchor=(0, 1.32), frameon=False)
ax.set_title("Outcome mix by service type", loc="left", pad=24); ax.grid(False)
avg = c.groupby(["Service Type", "Status"])["Total Duration Seconds"].sum() / c.groupby(["Service Type", "Status"]).Records.sum()
profiles["Call Outcomes Hourly"] = {
    "file": "cdr_status_type_hour_gold.csv", "grain": "Tower x hour x status x service type",
    "rows": len(c), "columns": len(pd.read_csv(GOLD / "cdr_status_type_hour_gold.csv", nrows=1).columns), "period": period(c),
    "facts": [f"Voice calls: {share.loc['Call', 'Dropped']:.2%} dropped, {share.loc['Call', 'Missed']:.2%} missed; texts: {share.loc['Text', 'Dropped']:.2%} dropped, {share.loc['Text', 'Missed']:.2%} missed.",
              f"Dropped calls last {avg.loc[('Call', 'Dropped')]:.0f} s on average against {avg.loc[('Call', 'Answered')]:.0f} s for answered calls, so customers notice them."],
    "use": "Call vs text reliability, call-duration KPIs and the Call Drop Rate / Text Failure Rate measures.",
    "chart": save(fig, "call_outcomes"), "sample": sample(c, ["Timestamp", "Tower", "Status", "Service Type", "Records", "Total Duration Seconds"])}

# ------------------------------------------------------------------ gold: signalling (PCMD)
s = pd.read_parquet(DATA / "signalling_hourly.parquet")
proc = (s.groupby("Procedure")["Total Duration ms"].sum() / s.groupby("Procedure").Procedures.sum()).sort_values()
fig, ax = plt.subplots(figsize=(7.2, 1.9))
ax.barh([str(p) for p in proc.index], proc.values, color=GREY, height=0.55)
for i, v in enumerate(proc.values):
    ax.text(v + 3, i, f"{v:.0f} ms", va="center", fontsize=8.5)
ax.set_title("Average duration by signalling procedure", loc="left"); ax.grid(False); ax.set_xlim(0, proc.max() * 1.18)
profiles["Signalling Hourly"] = {
    "file": "pcmd_stream_hour_gold.csv", "grain": "Tower x hour x procedure",
    "rows": len(s), "columns": len(pd.read_csv(GOLD / "pcmd_stream_hour_gold.csv", nrows=1).columns), "period": period(s),
    "facts": [f"{s.Procedures.sum():,} signalling procedures across {s.Procedure.nunique()} procedure types.",
              f"Network average {s['Total Duration ms'].sum() / s.Procedures.sum():.1f} ms; {s['Slow Procedures'].sum() / s.Procedures.sum():.2%} of procedures are slow.",
              "No call identifier is shared with the CDR feed, so signalling is linked to outcomes per tower-hour."],
    "use": "Signalling (PCMD) page, signalling anomaly detector and the H8 test (latency vs drops).",
    "chart": save(fig, "signalling"), "sample": sample(s, ["Timestamp", "Tower", "Procedure", "Procedures", "Total Duration ms", "P95 Duration ms"])}

# ------------------------------------------------------------------ gold: Prophet forecast
f = pd.read_parquet(DATA / "forecast_hourly.parquet")
f["Is Future"] = f["Is Future"].eq("Yes")
t0 = "Los Angeles"
ff = f[(f.Tower if "Tower" in f else f["Tower ID"]).eq(t0)] if "Tower" in f else f.merge(pd.read_parquet(DATA / "towers.parquet"), on="Tower ID").query("Tower == @t0")
ff = ff[ff.Timestamp >= ff.Timestamp.max() - pd.Timedelta(days=13)]
fig, ax = plt.subplots(figsize=(7.2, 2.4))
ax.fill_between(ff.Timestamp, ff["Forecast Lower"], ff["Forecast Upper"], color=LIGHT_GREY, alpha=0.6, lw=0, label="95% band")
ax.plot(ff.Timestamp, ff.Forecast, color=GREY, lw=1, label="Prophet forecast")
ax.plot(ff.Timestamp, ff.Actual, color=RED, lw=1, label="Actual")
ax.legend(ncol=3, fontsize=8, loc="upper left", frameon=False); date_axis(ax, interval=2)
ax.set_title(f"Prophet reference forecast, {t0}: last week of history and 7-day horizon", loc="left")
hist = f[~f["Is Future"]]
profiles["Forecast Hourly (Prophet)"] = {
    "file": "cdr_hour_forecast.csv", "grain": "Tower x hour, history plus a 7-day horizon",
    "rows": len(f), "columns": len(pd.read_csv(GOLD / "cdr_hour_forecast.csv", nrows=1).columns), "period": period(f),
    "facts": [f"{(~f['Is Future']).sum():,} history rows and {f['Is Future'].sum():,} future rows (7 days x 24 hours x 6 towers).",
              f"{hist['Anomaly Type'].isin(['Above range', 'Below range']).sum()} history tower-hours fall outside the 95% band: the legacy alert rule, kept for reference."],
    "use": "Legacy forecast-band measures and the historical fit; forward-looking measures use the ETS forecast instead.",
    "chart": save(fig, "forecast_prophet"), "sample": sample(f, ["Timestamp", "Actual", "Forecast", "Forecast Lower", "Forecast Upper", "Anomaly Type"])}

# ------------------------------------------------------------------ gold: incident log
inc = pd.read_parquet(DATA / "incidents.parquet")
fig, ax = plt.subplots(figsize=(7.2, 1.7))
for i, r in enumerate(inc.itertuples()):
    ax.barh(i, (r.End - r.Start).total_seconds() / 86400, left=r.Start, color=RED, height=0.5)
    ax.text(r.End + pd.Timedelta(hours=10), i, f"{r._1}  {r.Tower}: {r._3}", va="center", fontsize=8.5)
ax.set_yticks([]); ax.set_xlim(pd.Timestamp("2023-04-01"), pd.Timestamp("2023-06-05")); date_axis(ax)
ax.set_title("Logged incidents (ground truth for scoring detectors)", loc="left"); ax.invert_yaxis()
profiles["Incident Log"] = {
    "file": "incident_log.csv", "grain": "One row per incident",
    "rows": len(inc), "columns": len(pd.read_csv(GOLD / "incident_log.csv", nrows=1).columns), "period": f"{inc.Start.min():%d %b} to {inc.End.max():%d %b %Y}",
    "facts": ["; ".join(f"{r._1} {r.Tower} {r._3} ({r.Start:%d %b} to {r.End:%d %b})" for r in inc.itertuples()) + "."],
    "use": "Scores every anomaly detector (precision, time to detect) and labels incident hours in the Anomaly Log.",
    "chart": save(fig, "incidents"), "sample": sample(inc, ["Incident ID", "Tower", "Incident Type", "Start", "End"])}

# ------------------------------------------------------------------ Python analytics tables
ts = pd.read_csv(OUT / "tower_scorecard.csv").sort_values("risk_score")
fig, ax = plt.subplots(figsize=(7.2, 2.1))
ax.barh(ts.Tower, ts.risk_score, color=[RED if t == "High" else ("#EDA100" if t == "Medium" else GREY) for t in ts.risk_tier], height=0.55)
for i, (v, t) in enumerate(zip(ts.risk_score, ts.risk_tier)):
    ax.text(v + 1, i, f"{v:.0f}  {t}", va="center", fontsize=8.5)
ax.set_xlim(0, 100); ax.set_title("Tower risk score (0-100) and tier", loc="left"); ax.grid(False)
profiles["Tower Scorecard"] = {
    "file": "tower_scorecard.csv (notebook 08)", "grain": "One row per tower (1:1 with Tower)", "rows": len(ts), "columns": ts.shape[1], "period": "Scored on 13-26 May 2023; forecast week 27 May to 2 Jun",
    "facts": ["Risk = load-adjusted reliability gap 30%, drop-rate trend 20%, anomaly rate 20%, capacity utilisation 20%, signalling time 10%.",
              "Tiers: " + ", ".join(f"{r.Tower} {r.risk_score:.0f} {r.risk_tier}" for r in ts.sort_values('risk_score', ascending=False).itertuples()) + "."],
    "use": "Risk tier slicer, Tower Risk Score, recommended actions and next maintenance window on the Executive Overview and Tower Detail.",
    "chart": save(fig, "tower_scorecard"), "sample": {"columns": ["Tower", "risk_score", "risk_tier", "status"], "rows": ts.sort_values("risk_score", ascending=False)[["Tower", "risk_score", "risk_tier", "status"]].round(1).astype(str).values.tolist()[:4]}}

al = pd.read_csv(OUT / "anomaly_log.csv")
sev = al.groupby("severity").size().reindex(["High", "Medium", "Low"]).fillna(0)
fig, ax = plt.subplots(figsize=(7.2, 1.7))
ax.barh(sev.index, sev.values, color=[RED, "#EDA100", GREY], height=0.55)
for i, v in enumerate(sev.values):
    ax.text(v + 4, i, f"{v:.0f}", va="center", fontsize=8.5)
ax.invert_yaxis(); ax.set_title("Flagged tower-hours by severity", loc="left"); ax.grid(False)
profiles["Anomaly Log"] = {
    "file": "anomaly_log.csv (notebook 06)", "grain": "Tower-hour flagged by at least one detector", "rows": len(al), "columns": al.shape[1], "period": "1 Apr to 26 May 2023",
    "facts": [f"{len(al)} tower-hours flagged by any detector; {int(al.Consensus.sum())} meet the consensus rule ({int((al.severity == 'High').sum())} High, {int((al.severity == 'Medium').sum())} Medium).",
              f"{al.incident_id_ground_truth.notna().sum()} flagged hours fall inside a logged incident (used for scoring only)."],
    "use": "Anomaly Detection page, Tower Detail alerts and every anomaly measure (consensus detector).",
    "chart": save(fig, "anomaly_log"), "sample": sample(al.assign(Timestamp=pd.to_datetime(al.Timestamp)), ["Timestamp", "Tower", "severity", "detectors", "n_detectors"])}

ets = pd.read_csv(OUT / "python_forecast_hourly.csv", parse_dates=["Timestamp"])
ed = ets.assign(Date=ets.Timestamp.dt.floor("D")).groupby(["Date", "Tower"])[["Forecast", "Lower", "Upper"]].sum().reset_index()
fig, ax = plt.subplots(figsize=(7.2, 2.5))
tower_lines(ax, ed, "Date", "Forecast"); thousands_axis(ax); date_axis(ax, interval=1)
ax.set_title("ETS forecast: daily records by tower, next 7 days", loc="left", pad=22)
profiles["ETS Forecast Hourly"] = {
    "file": "python_forecast_hourly.csv (notebook 05)", "grain": "Tower x hour, 7-day horizon", "rows": len(ets), "columns": ets.shape[1], "period": f"{ets.Timestamp.min():%d %b} to {ets.Timestamp.max():%d %b %Y}",
    "facts": [f"Next 7 days: {ets.Forecast.sum():,.0f} records forecast network-wide (calibrated 95% range per hour).",
              "Intervals are scaled per daypart so held-out evening-peak coverage reaches about 96%."],
    "use": "Forecast Next 7D, Forecast Busy Hour Load, Capacity Utilisation % and the forecast chart (production forecast).",
    "chart": save(fig, "ets_forecast"), "sample": sample(ets, ["Timestamp", "Tower", "Forecast", "Lower", "Upper", "Daypart"])}

mw = pd.read_csv(OUT / "maintenance_windows.csv")
dsc = pd.read_csv(OUT / "detector_scorecard.csv")
fig, ax = plt.subplots(figsize=(7.2, 2.4))
ax.scatter(dsc.false_flags_per_week, dsc.precision, s=60, color=[RED if n == "Consensus" else GREY for n in dsc.detector], zorder=3)
for r in dsc.itertuples():
    off = (5, -11) if r.detector == "CUSUM drift" else (5, 3)
    ax.annotate(r.detector, (r.false_flags_per_week, r.precision), xytext=off, textcoords="offset points", fontsize=8)
pct_axis(ax); ax.set_xlabel("False flags per week (lower is better)"); ax.set_ylabel("Precision")
ax.set_title("Anomaly detectors: precision vs false alarms", loc="left")
fms = pd.read_csv(OUT / "forecast_model_summary.csv").sort_values("WAPE", ascending=False)
fig2, ax2 = plt.subplots(figsize=(7.2, 2.1))
ax2.barh(fms.model, fms.WAPE, color=[RED if str(c).lower() == "true" else GREY for c in fms.chosen], height=0.55)
for i, v in enumerate(fms.WAPE):
    ax2.text(v + 0.002, i, f"{v:.1%}", va="center", fontsize=8.5)
pct_axis(ax2, "x"); ax2.set_title("Forecast models: out-of-sample WAPE (lower is better)", loc="left"); ax2.grid(False)
hv = pd.read_csv(OUT / "hypothesis_verdicts.csv")
profiles["Python reference tables"] = {
    "file": "maintenance_windows.csv, detector_scorecard.csv, forecast_model_summary.csv, hypothesis_verdicts.csv", "grain": "Small reference tables",
    "rows": len(mw) + len(dsc) + len(fms) + len(hv), "columns": None, "period": "Fixed results of the latest notebook run",
    "facts": [f"Maintenance Windows: {len(mw)} rows, the two lowest-impact 3-hour windows per tower in the forecast week.",
              f"Detector Scorecard: {len(dsc)} detectors scored against the incident log; consensus precision {dsc.set_index('detector').loc['Consensus', 'precision']:.1%}.",
              f"Forecast Model Summary: {len(fms)} models ranked by WAPE; ETS chosen at {fms.set_index('model').loc['ETS', 'WAPE']:.1%}.",
              f"Hypothesis Verdicts: {len(hv)} hypotheses — " + ", ".join(f"{k} {v}" for k, v in hv.verdict.value_counts().items()) + "."],
    "use": "Statistical Insights page, Forecast & Capacity model table, maintenance windows and the evidence behind every recommendation.",
    "chart": save(fig, "detectors"), "chart2": save(fig2, "models"), "sample": None}

(HERE / "data_profiles.json").write_text(json.dumps(profiles, indent=1, default=str), encoding="utf-8")
print(len(profiles), "profiles:", ", ".join(profiles))
