# %% [markdown]
# # 01 — Data Preparation
#
# ## Introduction
# This notebook builds the clean analytical data layer used by notebooks 02–08. It reads the offline gold files, applies exactly the same transformation rules as the Power BI Power Query partitions, adds readable dimensions, reconciles totals against the Power BI DAX outputs, and saves parquet files with a data dictionary.
#
# **No hypotheses are tested here.** The goal is a trusted, reconciled starting point.
#
# ## Review
# - The pipeline follows a medallion pattern: bronze (raw CDR and PCMD streams) → silver (quality rules + tower enrichment) → gold (minute, hour and day aggregates, plus status × type and PCMD hourly extracts).
# - Phase 2 proved that `dax_engine.load_model()` reproduces the Power Query rules exactly (row counts and every measure matched Power BI). Reusing it here means the notebooks and the report start from identical data.
#
# ## Methodology
# 1. Load the model tables with the validated loader.
# 2. Add dimensions: timestamp, tower name, hour, daypart, peak period, day name and day type.
# 3. Check data quality: bronze → silver rule removals, nulls, duplicate keys, grain completeness.
# 4. Reconcile baseline totals with the Power BI references (`_daxValidation/reference`).
# 5. Save parquet files and `data_dictionary.md`.

# %%
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from src.common import *
import dax_engine as de

model = de.load_model(GOLD)
towers = model.towers[["Tower ID", "Tower", "City"]].copy()
print({k: len(getattr(model, k)) for k in ["hourly", "minute", "daily", "forecast", "outcomes", "signalling", "incidents"]})

# %% [markdown]
# ## Analysis
# ### 1. Add dimensions

# %%
EPOCH = pd.Timestamp("1970-01-01")
DAYPART = {**{h: "Morning" for h in range(6, 12)}, **{h: "Afternoon" for h in range(12, 17)},
           **{h: "Evening" for h in range(17, 22)}, **{h: "Night" for h in list(range(0, 6)) + [22, 23]}}

def enrich(df, has_time=True):
    out = df.copy()
    out["Date"] = EPOCH + pd.to_timedelta(out["Date"], unit="D")
    if has_time:
        out.insert(1, "Timestamp", out["Date"] + pd.to_timedelta(out["Time Key"], unit="m"))
        out["Hour"] = out["Time Key"] // 60
        out["Daypart"] = out["Hour"].map(DAYPART)
        out["Period"] = np.where(out["Hour"].between(17, 21), "Peak", "Off-peak")
    out["Day Name"] = out["Date"].dt.day_name()
    out["Day Type"] = np.where(out["Date"].dt.dayofweek >= 5, "Weekend", "Weekday")
    out = out.merge(towers[["Tower ID", "Tower"]], on="Tower ID", how="left")
    return out

hourly = enrich(model.hourly)
minute = enrich(model.minute)
daily = enrich(model.daily, has_time=False)
forecast = enrich(model.forecast)
outcomes = enrich(model.outcomes)
signalling = enrich(model.signalling)

inc_raw = pd.read_csv(GOLD / "incident_log.csv")
incidents = inc_raw.rename(columns={"incident_id": "Incident ID", "towerId": "Tower ID", "incident_type": "Incident Type",
                                    "start_ts": "Start", "end_ts": "End", "description": "Description",
                                    "expected_signature": "Expected Signature"})
incidents["Start"], incidents["End"] = pd.to_datetime(incidents["Start"]), pd.to_datetime(incidents["End"])
incidents = incidents.merge(towers[["Tower ID", "Tower"]], on="Tower ID").drop(columns=["City"])
hourly.head()

# %% [markdown]
# ### 2. Data quality checks

# %%
def count_rows(path):
    with open(path, "rb") as f:
        return sum(1 for _ in f) - 1

quality = pd.DataFrame([
    ("CDR", count_rows(ROOT / "data/bronze/cdr_stream_bronze.csv"), count_rows(SILVER / "cdr_stream_silver.csv")),
    ("PCMD", count_rows(ROOT / "data/bronze/pcmd_stream_bronze.csv"), count_rows(SILVER / "pcmd_stream_silver.csv")),
], columns=["stream", "bronze_rows", "silver_rows"])
quality["removed_by_rules"] = quality.bronze_rows - quality.silver_rows
quality["removed_pct"] = quality.removed_by_rules / quality.bronze_rows
quality

# %%
checks = []
expected_hours = hourly["Date"].nunique() * 24 * hourly["Tower"].nunique()
checks.append(("Hourly grain complete (every tower, every hour)", len(hourly) == expected_hours, f"{len(hourly):,} of {expected_hours:,}"))
checks.append(("No duplicate tower-hours", not hourly.duplicated(["Tower ID", "Timestamp"]).any(), ""))
checks.append(("Outcomes add up (answered + dropped + missed = records)", bool((hourly.Answered + hourly.Dropped + hourly.Missed == hourly.Records).all()), ""))
checks.append(("Service types add up (calls + texts = records)", bool((hourly.Calls + hourly.Texts == hourly.Records).all()), ""))
checks.append(("Minute = hour = day totals", minute.Records.sum() == hourly.Records.sum() == daily.Records.sum(), f"{hourly.Records.sum():,}"))
checks.append(("Status x type = hourly total", outcomes.Records.sum() == hourly.Records.sum(), ""))
checks.append(("No null keys", not hourly[["Tower ID", "Timestamp"]].isna().any().any(), ""))
checks.append(("Forecast history rows = hourly rows", int((forecast["Is Future"] == "No").sum()) == len(hourly), ""))
checks.append(("Every tower mapped to a name", hourly["Tower"].notna().all(), ""))
minute_coverage = len(minute) / (minute["Date"].nunique() * 1440 * 6)
checks.append(("Minute table is sparse (minutes with no events have no row)", minute_coverage < 1, f"{minute_coverage:.1%} of tower-minutes present"))
checks = pd.DataFrame(checks, columns=["check", "passed", "detail"])
assert checks.passed.all()
checks

# %% [markdown]
# ### 3. Reconcile with Power BI (DAX references from Phase 2)

# %%
ref_total = pd.read_csv(DAXVAL / "reference" / "g01_total.csv").iloc[0]
ref_tower = pd.read_csv(DAXVAL / "reference" / "g02_tower.csv").set_index("Tower[Tower]")
rec = pd.DataFrame({
    "metric": ["Total Records", "Dropped Events", "Missed Events", "Total Calls", "PCMD Procedures", "Forecast Band Breaches (Legacy)"],
    "power_bi": [ref_total["[Total Records]"], ref_total["[Dropped Events]"], ref_total["[Missed Events]"],
                 ref_total["[Total Calls]"], ref_total["[PCMD Procedures]"], ref_total["[Forecast Band Breaches (Legacy)]"]],
    "python": [hourly.Records.sum(), hourly.Dropped.sum(), hourly.Missed.sum(), hourly.Calls.sum(),
               signalling.Procedures.sum(), int(forecast["Anomaly Type"].isin(["Above range", "Below range"]).sum())],
})
rec["match"] = rec.power_bi == rec.python
by_tower = hourly.groupby("Tower").agg(records=("Records", "sum"), dropped=("Dropped", "sum"))
by_tower["drop_rate"] = by_tower.dropped / by_tower.records
by_tower["power_bi_drop_rate"] = ref_tower["[Drop Rate]"]
by_tower["match"] = np.isclose(by_tower.drop_rate, by_tower.power_bi_drop_rate, rtol=0, atol=1e-12)
assert rec.match.all() and by_tower.match.all()
display(rec)
by_tower

# %% [markdown]
# ### 4. Save the analytical layer

# %%
tables = {"network_hourly": hourly, "network_minute": minute, "network_daily": daily, "forecast_hourly": forecast,
          "call_outcomes_hourly": outcomes, "signalling_hourly": signalling, "incidents": incidents, "towers": towers}
for name, df in tables.items():
    df.to_parquet(DATA / f"{name}.parquet", index=False)

describe = {
    "Date": "Calendar day (UTC).", "Timestamp": "Start of the minute or hour window (UTC).", "Time Key": "Minute of day, 0-1439.",
    "Tower ID": "Tower GUID from the network feed.", "Tower": "Tower name (city).", "Hour": "Hour of day 0-23.",
    "Daypart": "Morning 06-11, Afternoon 12-16, Evening 17-21, Night 22-05.", "Period": "Peak = 17:00-21:59, otherwise Off-peak.",
    "Day Name": "Weekday name.", "Day Type": "Weekday or Weekend.", "Answered": "Answered CDR events.", "Dropped": "Dropped CDR events.",
    "Missed": "Missed CDR events.", "Calls": "Voice call events.", "Texts": "Text events.", "Records": "All CDR events.",
    "Actual": "Actual hourly records (blank for forecast hours).", "Forecast": "Prophet point forecast, 4 dp.",
    "Forecast Lower": "Lower 95% bound, 4 dp.", "Forecast Upper": "Upper 95% bound, 4 dp.", "Is Future": "Yes for forecast-horizon hours.",
    "Anomaly Type": "Above range / Below range / Within range / Future.", "Anomaly Importance": "Records beyond the nearest bound.",
    "Status": "Answered, Dropped or Missed.", "Service Type": "Call or Text.", "Total Duration Seconds": "Sum of event durations (s).",
    "Procedure": "PCMD procedure label.", "Procedures": "Procedure count.", "Total Duration ms": "Sum of procedure durations (ms).",
    "P95 Duration ms": "Hourly 95th percentile duration (ms).", "Slow Procedures": "Procedures over 500 ms.",
    "Incident ID": "Injected incident id.", "Incident Type": "Incident category.", "Start": "Incident start.", "End": "Incident end.",
    "Description": "What was injected.", "Expected Signature": "How the incident should show in the data.", "City": "City.",
}
lines = ["# Data Dictionary — `_PythonNotebook/data/`", "",
         "Built by `01_data_preparation.ipynb` from `data/gold/` with the Power Query rules validated in Phase 2. All timestamps are UTC.", ""]
for name, df in tables.items():
    lines += [f"## {name}.parquet", f"{len(df):,} rows", "", "| Column | Type | Description |", "|---|---|---|"]
    lines += [f"| {c} | {df[c].dtype} | {describe.get(c, '')} |" for c in df.columns]
    lines.append("")
(DATA / "data_dictionary.md").write_text("\n".join(lines), encoding="utf-8")
pd.DataFrame({"file": [f"{n}.parquet" for n in tables], "rows": [len(t) for t in tables.values()], "columns": [t.shape[1] for t in tables.values()]})

# %% [markdown]
# ### 5. A first look: daily network volume

# %%
d = daily.groupby("Date").Records.sum()
fig, ax = plt.subplots(figsize=(10, 3.4))
ax.plot(d.index, d.values, color=GREY, lw=1.6)
ax.plot(d.index, d.rolling(7).mean(), color=RED, lw=2.2)
ax.annotate("7-day average", (d.index[-1], d.rolling(7).mean().iloc[-1]), xytext=(4, 0), textcoords="offset points", va="center", fontsize=9)
ax.annotate("Daily records", (d.index[-1], d.values[-1]), xytext=(4, 8), textcoords="offset points", va="center", fontsize=9, color=MUTED)
thousands_axis(ax)
date_axis(ax)
ax.set_title("Daily network records, all towers")
ax.set_xlabel(None)
save_fig(fig, "01", "daily_network_records")
plt.show()

# %% [markdown]
# ## Conclusion
# - The analytical layer reproduces the Power BI model exactly: row counts, outcome and service identities, and baseline totals all reconcile, including tower-level drop rates to 1e-12.
# - Silver quality rules remove 0.30% of CDR rows and 0.20% of PCMD rows (missing or unknown towers, missing status, zero durations).
# - Traffic grows steadily with a clear weekly rhythm, so trend and weekly seasonality must be modelled (notebooks 04–05).
#
# ## Recommendations
# - Treat these parquet files as the single source for notebooks 02–08; re-run this notebook whenever the gold files change.
# - Keep the minute table's sparsity in mind: per-minute averages must divide by calendar minutes, not rows.
