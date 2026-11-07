"""Python re-implementation of every DAX measure in the Network Reliability semantic model.

Two parts:
  1. load_model()  - rebuilds each model table from the gold CSVs using the same rules as
                     the Power Query (M) partitions (types, UTC timestamp parsing, keys,
                     4-decimal rounding, anomaly classification).
  2. Engine        - evaluates measures in a filter context that mirrors DAX semantics:
                     BLANK handling, DIVIDE, KEEPFILTERS / REMOVEFILTERS / ALLSELECTED,
                     DATEADD / DATESINPERIOD / DATESMTD on a marked date table, and FORMAT.

BLANK is represented by None.
"""
from __future__ import annotations

import calendar
import datetime as dt
import math
from dataclasses import dataclass, field, replace
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd

EPOCH = dt.date(1970, 1, 1)
PEAK_HOURS = range(17, 22)

# ----------------------------------------------------------------------------------------
# 1. Data load (mirrors the Power Query partitions)
# ----------------------------------------------------------------------------------------


def _ord(d) -> int:
    return (d - EPOCH).days


def _from_ord(n: int) -> dt.date:
    return EPOCH + dt.timedelta(days=int(n))


def _parse_ts(series: pd.Series) -> pd.Series:
    # M: DateTime.FromText(Text.Start([col], 19)) - the trailing "Z" is dropped, values kept as UTC clock time
    return pd.to_datetime(series.str.slice(0, 19), format="%Y-%m-%dT%H:%M:%S")


def _keys(ts: pd.Series):
    days = ((ts.dt.normalize() - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1)).astype(np.int64)
    tk = (ts.dt.hour * 60 + ts.dt.minute).astype(np.int64)
    return days, tk


def m_round(x, digits=4):
    """Number.Round(x, 4) with the default RoundingMode.ToEven (scale, round half to even, unscale)."""
    return np.round(np.asarray(x, dtype=float), digits)


@dataclass
class Model:
    hourly: pd.DataFrame
    minute: pd.DataFrame
    daily: pd.DataFrame
    forecast: pd.DataFrame
    outcomes: pd.DataFrame
    signalling: pd.DataFrame
    incidents: pd.DataFrame
    dates: pd.DataFrame
    times: pd.DataFrame
    towers: pd.DataFrame
    thresholds: list = field(default_factory=list)
    multipliers: list = field(default_factory=list)
    metric_selector: list = field(default_factory=list)
    scorecard: pd.DataFrame | None = None
    anomaly_log: pd.DataFrame | None = None
    ets: pd.DataFrame | None = None
    maintenance: pd.DataFrame | None = None
    verdicts: pd.DataFrame | None = None
    detectors: pd.DataFrame | None = None
    models: pd.DataFrame | None = None


def _read(gold: Path, name: str) -> pd.DataFrame:
    return pd.read_csv(gold / name, dtype=str, keep_default_na=False, encoding="utf-8")


def _network(df: pd.DataFrame, ts_col: str) -> pd.DataFrame:
    days, tk = _keys(_parse_ts(df[ts_col]))
    return pd.DataFrame({
        "Date": days, "Time Key": tk, "Tower ID": df["towerId"],
        "Answered": df["answered"].astype(np.int64), "Dropped": df["dropped"].astype(np.int64),
        "Missed": df["missed"].astype(np.int64), "Calls": df["call"].astype(np.int64),
        "Texts": df["text"].astype(np.int64), "Records": df["totalRecords_CDR"].astype(np.int64),
    })


def _ts_keys(series: pd.Series):
    """DateTime.FromText on 'yyyy-MM-dd HH:mm:ss' text -> (day ordinal, time key)."""
    return _keys(pd.to_datetime(series, format="%Y-%m-%d %H:%M:%S"))


def load_analytics(out_dir):
    """Python Analytics tables (Phase 4), mirroring their Power Query partitions."""
    out = Path(out_dir)
    sc = _read(out, "tower_scorecard.csv")
    scorecard = pd.DataFrame({
        "Tower ID": sc["Tower ID"], "Risk Score": sc["risk_score"].astype(float), "Risk Tier": sc["risk_tier"],
        "Risk Rank": sc["rank"].astype(np.int64), "Reliability Gap": sc["reliability_gap"].astype(float),
        "Drop Trend pp": sc["drop_trend_pp"].astype(float), "ETS Forecast 7D": sc["forecast_7d"].astype(float),
        "ETS Busy Hour Upper": sc["forecast_busy_hour"].astype(float), "Clean P99 Hour": sc["p99_clean"].astype(float),
        "Capacity Status": sc["status"],
        "Capacity Status Sort": np.where(sc["status"].str.startswith("At risk"), 1, np.where(sc["status"].str.startswith("Watch"), 2, 3)),
        "Recommended Actions": sc["recommended_actions"],
    })
    a = _read(out, "anomaly_log.csv")
    days, tk = _ts_keys(a["Timestamp"])
    anomaly_log = pd.DataFrame({"Date": days, "Time Key": tk, "Tower ID": a["Tower ID"],
                                **{n: (a[c] == "True").to_numpy() for n, c in [
                                    ("Volume Flag", "D2"), ("Drop Rate Flag", "D3"), ("Signalling Flag", "D4"),
                                    ("CUSUM Flag", "D6"), ("Consensus", "Consensus")]},
                                "Severity": a["severity"],
                                "Ground Truth Incident": np.where(a["incident_id_ground_truth"] == "", None, a["incident_id_ground_truth"])})
    e = _read(out, "python_forecast_hourly.csv")
    days, tk = _ts_keys(e["Timestamp"])
    ets = pd.DataFrame({"Date": days, "Time Key": tk, "Tower ID": e["Tower ID"], "ETS Forecast": e["Forecast"].astype(float),
                        "ETS Lower": e["Lower"].astype(float), "ETS Upper": e["Upper"].astype(float)})
    m = _read(out, "maintenance_windows.csv")
    maintenance = pd.DataFrame({"Tower ID": m["Tower ID"], "Window Rank": m["Rank"].astype(np.int64),
                                "Window Start": pd.to_datetime(m["Window Start"]), "Window End": pd.to_datetime(m["Window End"])})
    v = _read(out, "hypothesis_verdicts.csv")
    verdicts = pd.DataFrame({"Verdict": v["verdict"]})
    dsc = _read(out, "detector_scorecard.csv")
    detectors = pd.DataFrame({"Detector": dsc["detector"], "Precision": dsc["precision"].astype(float),
                              "False Flags per Week": dsc["false_flags_per_week"].astype(float)})
    ms = _read(out, "forecast_model_summary.csv")
    models = pd.DataFrame({"Model": ms["model"], "Model Rank": ms["rank"].astype(np.int64), "WAPE": ms["WAPE"].astype(float),
                           "Peak Coverage": ms["coverage_peak"].astype(float)})
    return dict(scorecard=scorecard, anomaly_log=anomaly_log, ets=ets, maintenance=maintenance,
                verdicts=verdicts, detectors=detectors, models=models)


def load_model(gold_dir, outputs_dir=None) -> Model:
    gold = Path(gold_dir)
    hourly = _network(_read(gold, "cdr_stream_hour_gold.csv"), "datetime")
    minute = _network(_read(gold, "cdr_stream_minute_gold.csv"), "date")

    d = _read(gold, "cdr_stream_day_gold.csv")
    daily = pd.DataFrame({
        "Date": pd.to_datetime(d["datetime"], format="%Y-%m-%d").map(lambda t: _ord(t.date())).astype(np.int64),
        "Tower ID": d["towerId"], "Records": d["totalRecords_CDR"].astype(np.int64),
    })

    f = _read(gold, "cdr_hour_forecast.csv")
    days, tk = _keys(_parse_ts(f["ds"]))
    actual = pd.to_numeric(f["y"].replace("", np.nan))
    fc, lo, up = m_round(f["yhat"].astype(float)), m_round(f["yhat_lower"].astype(float)), m_round(f["yhat_upper"].astype(float))
    is_future = np.where(actual.isna(), "Yes", "No")
    anom = np.select([actual.isna(), actual > up, actual < lo], ["Future", "Above range", "Below range"], "Within range")
    importance = np.select([actual.isna(), actual > up, actual < lo],
                           [np.nan, m_round(actual - up), m_round(lo - actual)], 0.0)
    forecast = pd.DataFrame({"Date": days, "Time Key": tk, "Tower ID": f["towerId"], "Actual": actual.astype(float),
                             "Forecast": fc, "Forecast Lower": lo, "Forecast Upper": up, "Is Future": is_future,
                             "Anomaly Type": anom, "Anomaly Importance": importance})

    c = _read(gold, "cdr_status_type_hour_gold.csv")
    days, tk = _keys(_parse_ts(c["datetime"]))
    outcomes = pd.DataFrame({"Date": days, "Time Key": tk, "Tower ID": c["towerId"],
                             "Status": c["status"].str.title(), "Service Type": c["type"].str.title(),
                             "Records": c["records"].astype(float).round().astype(np.int64),
                             "Total Duration Seconds": c["total_duration_s"].astype(float).round().astype(np.int64)})

    s = _read(gold, "pcmd_stream_hour_gold.csv")
    days, tk = _keys(_parse_ts(s["datetime"]))
    signalling = pd.DataFrame({"Date": days, "Time Key": tk, "Tower ID": s["towerId"],
                               "Procedure": "Procedure " + s["ProcedureId"].astype(int).astype(str),
                               "Procedures": s["procedures"].astype(np.int64),
                               "Total Duration ms": m_round(s["total_duration_ms"].astype(float)),
                               "P95 Duration ms": m_round(s["p95_duration_ms"].astype(float)),
                               "Slow Procedures": s["slow_procedures"].astype(np.int64)})

    inc = _read(gold, "incident_log.csv")
    incidents = pd.DataFrame({"Incident ID": inc["incident_id"], "Tower ID": inc["towerId"]})

    # Date: range taken from the forecast file
    all_days = np.arange(forecast["Date"].min(), forecast["Date"].max() + 1)
    dd = [_from_ord(n) for n in all_days]
    dates = pd.DataFrame({
        "Date": all_days, "Month": [x.strftime("%b %Y") for x in dd],
        "Week Start": [_ord(x - dt.timedelta(days=x.weekday())) for x in dd],
        "Day Type": ["Weekend" if x.weekday() >= 5 else "Weekday" for x in dd],
    })
    keys = np.arange(1440)
    hours = keys // 60
    times = pd.DataFrame({
        "Time Key": keys, "Hour": hours, "Hour Label": [f"{h:02d}:00" for h in hours],
        "Daypart": np.select([(hours >= 6) & (hours <= 11), (hours >= 12) & (hours <= 16), (hours >= 17) & (hours <= 21)],
                             ["Morning", "Afternoon", "Evening"], "Night"),
        "Period": np.where((hours >= 17) & (hours <= 21), "Peak", "Off-peak"),
    })
    towers = d[["towerId", "City"]].drop_duplicates("towerId").rename(columns={"towerId": "Tower ID"})
    towers["Tower"] = towers["City"]
    towers = towers.sort_values("Tower").reset_index(drop=True)

    metric_selector = [("Records", "'_Measures'[Total Records]"), ("Drop Rate", "'_Measures'[Drop Rate]"),
                       ("Miss Rate", "'_Measures'[Miss Rate]"), ("Answer Rate", "'_Measures'[Answer Rate]"),
                       ("Anomaly Hours", "'_Measures'[Anomaly Hours]"),
                       ("Signalling Duration (ms)", "'_Measures'[Avg Procedure Duration (ms)]")]
    extra = load_analytics(outputs_dir) if outputs_dir is not None else {}
    return Model(hourly, minute, daily, forecast, outcomes, signalling, incidents, dates, times, towers,
                 thresholds=[k / 200 for k in range(2, 41)], multipliers=[k / 100 for k in range(100, 201, 5)],
                 metric_selector=metric_selector, **extra)


# ----------------------------------------------------------------------------------------
# 2. DAX semantics helpers
# ----------------------------------------------------------------------------------------


def blank(x) -> bool:
    """DAX BLANK. NaN is a real DAX value (e.g. STDEVX.S of one row), so it is NOT blank."""
    return x is None or x is pd.NaT


def DIVIDE(a, b):
    if blank(a) or blank(b) or b == 0:
        return None
    return a / b


def add(a, b):
    if blank(a) and blank(b):
        return None
    return (0 if blank(a) else a) + (0 if blank(b) else b)


def sub(a, b):
    if blank(a) and blank(b):
        return None
    return (0 if blank(a) else a) - (0 if blank(b) else b)


def _num(x):
    """Python scalar from numpy."""
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    return x


def _round_half_away(x: float, digits: int) -> Decimal:
    q = Decimal(1).scaleb(-digits)
    return Decimal(repr(float(x))).quantize(q, rounding=ROUND_HALF_UP)


def FORMAT(x, fmt: str) -> str:
    """The subset of DAX FORMAT patterns used by the model."""
    if blank(x):
        return ""
    if isinstance(x, (dt.date, dt.datetime, pd.Timestamp)):
        if fmt == "dd mmm yyyy":
            return x.strftime("%d %b %Y")
        if fmt == "ddd dd mmm hh:nn":
            return x.strftime("%a %d %b %H:%M")
        if fmt == "hh:nn":
            return x.strftime("%H:%M")
        raise ValueError(fmt)
    if fmt == "0":
        return f"{_round_half_away(x, 0):f}"
    if fmt in ("0.00%", "0.0%"):
        digits = 2 if fmt == "0.00%" else 1
        return f"{_round_half_away(x * 100, digits):f}%"
    if fmt == "#,##0":
        return f"{int(_round_half_away(x, 0)):,}"
    if fmt == "+#,##0;-#,##0;0":
        # The section is chosen after rounding: -0.2 rounds to 0 and uses the zero section
        r = int(_round_half_away(x, 0))
        if r > 0:
            return "+" + f"{r:,}"
        if r < 0:
            return "-" + f"{-r:,}"
        return "0"
    raise ValueError(fmt)


# ----------------------------------------------------------------------------------------
# 3. Filter context
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Ctx:
    dates: frozenset | None = None        # Date[Date] ordinals visible (None = all)
    times: frozenset | None = None        # Time[Time Key] visible
    towers: frozenset | None = None       # Tower[Tower ID] visible
    date_filtered: bool = False
    time_filtered: bool = False
    tower_col_filtered: bool = False      # direct filter on Tower[Tower]
    c_service: frozenset | None = None    # Call Outcomes Hourly[Service Type]
    c_status: frozenset | None = None     # Call Outcomes Hourly[Status]
    s_procedure: frozenset | None = None  # Signalling Hourly[Procedure]
    f_anomaly: frozenset | None = None    # Forecast Hourly[Anomaly Type]
    f_future: frozenset | None = None     # Forecast Hourly[Is Future]
    threshold: frozenset | None = None    # Drop Rate Threshold selection
    multiplier: frozenset | None = None   # Capacity Multiplier selection
    metric: frozenset | None = None       # Metric Selector label selection
    tier_towers: frozenset | None = None  # towers reached through a 'Tower Scorecard' filter (1:1, both directions)
    a_severity: frozenset | None = None   # Anomaly Log[Severity]
    verdict: frozenset | None = None      # Hypothesis Verdicts[Verdict]
    detector: frozenset | None = None     # Detector Scorecard[Detector]
    model_sel: frozenset | None = None    # Forecast Model Summary[Model]


def _inter(a, b):
    if a is None:
        return frozenset(b)
    return a & frozenset(b)


class Engine:
    def __init__(self, model: Model):
        self.m = model
        self.all_dates = np.array(model.dates["Date"])
        self.all_dates_set = frozenset(int(x) for x in self.all_dates)
        self.date_attr = model.dates.set_index("Date")
        self.time_df = model.times
        self.tower_name = dict(zip(model.towers["Tower ID"], model.towers["Tower"]))
        self.tower_id = {v: k for k, v in self.tower_name.items()}
        self.first = int(model.hourly["Date"].min())
        self.last = int(model.hourly["Date"].max())
        self.hour_keys = {h: frozenset(int(k) for k in model.times.loc[model.times["Hour"] == h, "Time Key"]) for h in range(24)}
        self.peak_keys = frozenset(int(k) for k in model.times.loc[model.times["Period"] == "Peak", "Time Key"])
        self.weekend = frozenset(int(x) for x in model.dates.loc[model.dates["Day Type"] == "Weekend", "Date"])
        self.weekday = frozenset(int(x) for x in model.dates.loc[model.dates["Day Type"] == "Weekday", "Date"])
        self._arrays = {}
        for name in ("hourly", "minute", "daily", "forecast", "outcomes", "signalling", "incidents", "scorecard",
                     "anomaly_log", "ets", "maintenance", "verdicts", "detectors", "models"):
            df = getattr(model, name)
            if df is not None:
                self._arrays[name] = {c: df[c].to_numpy() for c in df.columns}
        self.base = Ctx()
        self._mask_cache = {}
        self._memo = {}
        self.measures = MEASURES

    # -- context helpers -----------------------------------------------------------------
    def set_query_base(self, base: Ctx):
        self.base = base
        self._memo.clear()

    def mask(self, table: str, ctx: Ctx):
        a = self._arrays[table]
        key = (table, ctx.dates if "Date" in a else None, ctx.times if "Time Key" in a else None, ctx.towers, ctx.tier_towers,
               ctx.c_service if table == "outcomes" else None, ctx.c_status if table == "outcomes" else None,
               ctx.s_procedure if table == "signalling" else None,
               ctx.f_anomaly if table == "forecast" else None, ctx.f_future if table == "forecast" else None,
               ctx.a_severity if table == "anomaly_log" else None, ctx.verdict if table == "verdicts" else None,
               ctx.detector if table == "detectors" else None, ctx.model_sel if table == "models" else None)
        hit = self._mask_cache.get(key)
        if hit is not None:
            return hit
        n = len(next(iter(a.values())))
        mk = np.ones(n, dtype=bool)
        if ctx.dates is not None and "Date" in a:
            mk &= np.isin(a["Date"], list(ctx.dates))
        if ctx.times is not None and "Time Key" in a:
            mk &= np.isin(a["Time Key"], list(ctx.times))
        if ctx.towers is not None and "Tower ID" in a:
            mk &= np.isin(a["Tower ID"], list(ctx.towers))
        if ctx.tier_towers is not None and "Tower ID" in a:
            mk &= np.isin(a["Tower ID"], list(ctx.tier_towers))
        if table == "anomaly_log" and ctx.a_severity is not None:
            mk &= np.isin(a["Severity"], list(ctx.a_severity))
        if table == "verdicts" and ctx.verdict is not None:
            mk &= np.isin(a["Verdict"], list(ctx.verdict))
        if table == "detectors" and ctx.detector is not None:
            mk &= np.isin(a["Detector"], list(ctx.detector))
        if table == "models" and ctx.model_sel is not None:
            mk &= np.isin(a["Model"], list(ctx.model_sel))
        if table == "outcomes":
            if ctx.c_service is not None:
                mk &= np.isin(a["Service Type"], list(ctx.c_service))
            if ctx.c_status is not None:
                mk &= np.isin(a["Status"], list(ctx.c_status))
        if table == "signalling" and ctx.s_procedure is not None:
            mk &= np.isin(a["Procedure"], list(ctx.s_procedure))
        if table == "forecast":
            if ctx.f_anomaly is not None:
                mk &= np.isin(a["Anomaly Type"], list(ctx.f_anomaly))
            if ctx.f_future is not None:
                mk &= np.isin(a["Is Future"], list(ctx.f_future))
        self._mask_cache[key] = mk
        return mk

    def col(self, table, column, ctx):
        return self._arrays[table][column][self.mask(table, ctx)]

    def SUM(self, table, column, ctx):
        v = self.col(table, column, ctx)
        if v.dtype.kind == "f":
            v = v[~np.isnan(v)]
        return None if len(v) == 0 else _num(v.sum())

    def COUNTROWS(self, table, ctx):
        n = int(self.mask(table, ctx).sum())
        return None if n == 0 else n

    def visible_dates(self, ctx):
        return self.all_dates_set if ctx.dates is None else ctx.dates

    def visible_times(self, ctx):
        return frozenset(range(1440)) if ctx.times is None else ctx.times

    def visible_towers(self, ctx):
        v = frozenset(self.tower_name) if ctx.towers is None else ctx.towers
        return v if ctx.tier_towers is None else v & ctx.tier_towers

    def MIN_DATE(self, ctx):
        v = self.visible_dates(ctx)
        return min(v) if v else None

    def MAX_DATE(self, ctx):
        v = self.visible_dates(ctx)
        return max(v) if v else None

    def with_dates(self, ctx, dates):
        """A filter on Date[Date] of a marked date table replaces every Date filter."""
        return replace(ctx, dates=frozenset(dates) & self.all_dates_set, date_filtered=True)

    def remove_dates(self, ctx):
        return replace(ctx, dates=None, date_filtered=False)

    def remove_times(self, ctx):
        return replace(ctx, times=None, time_filtered=False)

    def dateadd_days(self, ctx, n):
        return self.with_dates(ctx, {d + n for d in self.visible_dates(ctx)})

    def dateadd_months(self, ctx, n):
        out = set()
        for d in self.visible_dates(ctx):
            x = _from_ord(d)
            y, m = divmod(x.month - 1 + n, 12)
            y, m = x.year + y, m + 1
            out.add(_ord(dt.date(y, m, min(x.day, calendar.monthrange(y, m)[1]))))
        return self.with_dates(ctx, out)

    # -- measure evaluation ----------------------------------------------------------------
    def eval(self, name: str, ctx: Ctx):
        key = (name, ctx)
        if key in self._memo:
            return self._memo[key]
        val = self.measures[name](self, ctx)
        val = None if blank(val) else _num(val)
        self._memo[key] = val
        return val

    def __call__(self, name, ctx):
        return self.eval(name, ctx)


# ----------------------------------------------------------------------------------------
# 4. Measures (one function per DAX measure, same names)
# ----------------------------------------------------------------------------------------
MEASURES = {}


def measure(name):
    def deco(fn):
        MEASURES[name] = fn
        return fn
    return deco


def _grouped(e: Engine, table, keys, value, ctx, agg="sum"):
    mk = e.mask(table, ctx)
    if not mk.any():
        return None
    a = e._arrays[table]
    df = pd.DataFrame({k: a[k][mk] for k in keys})
    df["v"] = a[value][mk]
    return df.groupby(keys, sort=False)["v"].sum()


# ---- 99 Helpers -------------------------------------------------------------------------
@measure("Drop Rate Threshold Value")
def _(e, c):
    sel = e.m.thresholds if c.threshold is None else sorted(c.threshold)
    return sel[0] if len(sel) == 1 else 0.10


@measure("Capacity Multiplier Value")
def _(e, c):
    sel = e.m.multipliers if c.multiplier is None else sorted(c.multiplier)
    return sel[0] if len(sel) == 1 else 1.25


@measure("Hours in Selection")
def _(e, c):
    mk = e.mask("hourly", c)
    if not mk.any():
        return None
    a = e._arrays["hourly"]
    return len(set(zip(a["Date"][mk], a["Time Key"][mk])))


@measure("Data Days in Selection")
def _(e, c):
    n = sum(1 for d in e.visible_dates(c) if e.first <= d <= e.last)
    return None if n == 0 else n


@measure("History Tower-Hours")
def _(e, c):
    return e.COUNTROWS("forecast", replace(c, f_future=_inter(c.f_future, {"No"})))


@measure("Daily Table Records")
def _(e, c):
    return e.SUM("daily", "Records", c)


@measure("Minute Table Records")
def _(e, c):
    return e.SUM("minute", "Records", c)


@measure("Grain Reconciliation Check")
def _(e, c):
    total = e("Total Records", c)
    if c.time_filtered or blank(total):
        return None
    return "OK" if total == e("Daily Table Records", c) and total == e("Minute Table Records", c) else "Mismatch"


@measure("Selected Metric Title")
def _(e, c):
    rows = [r for r in e.m.metric_selector if c.metric is None or r[0] in c.metric]
    metric = rows[0][0] if len(rows) == 1 else "Records"
    towers = e.visible_towers(c)
    tower = e.tower_name[next(iter(towers))] if c.tower_col_filtered and len(towers) == 1 else "all towers"
    return f"{metric} by {tower}"


# ---- 05 Time Intelligence: data window ----------------------------------------------------
@measure("Last Data Date")
def _(e, c):
    return _from_ord(e.last)


@measure("First Data Date")
def _(e, c):
    return _from_ord(e.first)


# ---- 01 Volume & Traffic ------------------------------------------------------------------
for _name, _col in [("Total Records", "Records"), ("Total Calls", "Calls"), ("Total Texts", "Texts"),
                    ("Answered Events", "Answered"), ("Dropped Events", "Dropped"), ("Missed Events", "Missed")]:
    MEASURES[_name] = (lambda col: (lambda e, c: e.SUM("hourly", col, c)))(_col)


@measure("Avg Records per Hour")
def _(e, c):
    return DIVIDE(e("Total Records", c), e("Hours in Selection", c))


@measure("Avg Records per Day")
def _(e, c):
    mk = e.mask("hourly", c)
    days = len(set(e._arrays["hourly"]["Date"][mk])) or None
    return DIVIDE(e("Total Records", c), days)


@measure("Busy Hour Records")
def _(e, c):
    g = _grouped(e, "hourly", ["Date", "Time Key"], "Records", c)
    return None if g is None else g.max()


@measure("Busy Hour")
def _(e, c):
    if blank(e("Total Records", c)):
        return None
    vis = e.visible_times(c)
    rows = []
    for h in range(24):
        keys = e.hour_keys[h] & vis
        if keys:
            rows.append((f"{h:02d}:00", e("Total Records", replace(c, times=keys, time_filtered=True))))
    vals = [v for _, v in rows if not blank(v)]
    if not vals:
        top = rows
    else:
        best = max(vals)
        top = [r for r in rows if r[1] == best]
    return max(label for label, _ in top)


@measure("Busy Hour Ratio")
def _(e, c):
    return DIVIDE(e("Busy Hour Records", c), e("Avg Records per Hour", c))


@measure("Peak Period Share")
def _(e, c):
    peak = e("Total Records", replace(c, times=_inter(c.times, e.peak_keys), time_filtered=True))
    return DIVIDE(peak, e("Total Records", c))


@measure("Avg Records per Minute")
def _(e, c):
    days = e("Data Days in Selection", c)
    minutes = None if blank(days) else days * len(e.visible_times(c))
    return DIVIDE(e.SUM("minute", "Records", c), minutes)


@measure("Busy Minute Records")
def _(e, c):
    g = _grouped(e, "minute", ["Date", "Time Key"], "Records", c)
    return None if g is None else g.max()


# ---- 02 Reliability -----------------------------------------------------------------------
@measure("Drop Rate")
def _(e, c):
    return DIVIDE(e("Dropped Events", c), e("Total Records", c))


@measure("Miss Rate")
def _(e, c):
    return DIVIDE(e("Missed Events", c), e("Total Records", c))


@measure("Answer Rate")
def _(e, c):
    return DIVIDE(e("Answered Events", c), e("Total Records", c))


@measure("Failure Rate")
def _(e, c):
    return DIVIDE(add(e("Dropped Events", c), e("Missed Events", c)), e("Total Records", c))


def _outcomes(e, c, status=None, service=None, column="Records"):
    cc = c
    if status is not None:
        cc = replace(cc, c_status=_inter(cc.c_status, status))
    if service is not None:
        cc = replace(cc, c_service=_inter(cc.c_service, service))
    return e.SUM("outcomes", column, cc)


@measure("Call Drop Rate")
def _(e, c):
    return DIVIDE(_outcomes(e, c, {"Dropped"}, {"Call"}), _outcomes(e, c, None, {"Call"}))


@measure("Text Failure Rate")
def _(e, c):
    return DIVIDE(_outcomes(e, c, {"Dropped", "Missed"}, {"Text"}), _outcomes(e, c, None, {"Text"}))


@measure("Network Drop Rate")
def _(e, c):
    # REMOVEFILTERS('Tower') also clears filters on 'Tower Scorecard': with a 1:1 relationship each table is part
    # of the other's expanded table.
    return e("Drop Rate", replace(c, towers=None, tower_col_filtered=False, tier_towers=None))


@measure("Drop Rate vs Network (bps)")
def _(e, c):
    rate = e("Drop Rate", c)
    return None if blank(rate) else sub(rate, e("Network Drop Rate", c)) * 10000


@measure("Drop Threshold Breach")
def _(e, c):
    rate = e("Drop Rate", c)
    return None if blank(rate) else (1 if rate > e("Drop Rate Threshold Value", c) else 0)


@measure("Towers Above Threshold")
def _(e, c):
    if blank(e("Total Records", c)):
        return None
    thr = e("Drop Rate Threshold Value", c)
    n = 0
    for t in e.visible_towers(c):
        r = e("Drop Rate", replace(c, towers=frozenset([t])))
        n += int(not blank(r) and r > thr)
    return n


@measure("Tower-Hours Above Threshold")
def _(e, c):
    if blank(e("Total Records", c)):
        return None
    thr = e("Drop Rate Threshold Value", c)
    mk = e.mask("hourly", c)
    a = e._arrays["hourly"]
    df = pd.DataFrame({"t": a["Tower ID"][mk], "d": a["Date"][mk], "k": a["Time Key"][mk],
                       "drop": a["Dropped"][mk], "rec": a["Records"][mk]})
    g = df.groupby(["t", "d", "k"], sort=False)[["drop", "rec"]].sum()
    rate = np.where(g["rec"] != 0, g["drop"] / g["rec"].where(g["rec"] != 0, 1), np.nan)
    return int(np.nansum(rate > thr))


@measure("Avg Answered Call Duration (s)")
def _(e, c):
    return DIVIDE(_outcomes(e, c, {"Answered"}, {"Call"}, "Total Duration Seconds"), _outcomes(e, c, {"Answered"}, {"Call"}))


@measure("Avg Dropped Call Duration (s)")
def _(e, c):
    return DIVIDE(_outcomes(e, c, {"Dropped"}, {"Call"}, "Total Duration Seconds"), _outcomes(e, c, {"Dropped"}, {"Call"}))


# ---- 03 Service Mix -----------------------------------------------------------------------
@measure("Call Share")
def _(e, c):
    return DIVIDE(e("Total Calls", c), e("Total Records", c))


@measure("Text Share")
def _(e, c):
    return DIVIDE(e("Total Texts", c), e("Total Records", c))


@measure("Call to Text Ratio")
def _(e, c):
    return DIVIDE(e("Total Calls", c), e("Total Texts", c))


# ---- 04 Towers & Geography ----------------------------------------------------------------
@measure("Active Towers")
def _(e, c):
    mk = e.mask("hourly", c)
    n = len(set(e._arrays["hourly"]["Tower ID"][mk]))
    return None if n == 0 else n


@measure("Tower Traffic Share")
def _(e, c):
    allsel = replace(c, towers=e.base.towers, tower_col_filtered=e.base.tower_col_filtered, tier_towers=e.base.tier_towers)
    return DIVIDE(e("Total Records", c), e("Total Records", allsel))


@measure("Tower Drop Rate Rank")
def _(e, c):
    rate = e("Drop Rate", c)
    if len(e.visible_towers(c)) != 1 or blank(rate):
        return None
    values = set()
    for t in e.visible_towers(e.base):
        v = e("Drop Rate", replace(c, towers=frozenset([t]), tower_col_filtered=True))
        values.add(0.0 if blank(v) else v)
    return 1 + sum(1 for v in values if v > rate)


@measure("Worst Tower")
def _(e, c):
    rows = [(e.tower_name[t], e("Drop Rate", replace(c, towers=frozenset([t]), tower_col_filtered=True))) for t in e.visible_towers(c)]
    rows = [r for r in rows if not blank(r[1])]
    if not rows:
        return None
    best = max(r[1] for r in rows)
    return max(n for n, v in rows if v == best)


@measure("Worst Tower Drop Rate")
def _(e, c):
    vals = [e("Drop Rate", replace(c, towers=frozenset([t]), tower_col_filtered=True)) for t in e.visible_towers(c)]
    vals = [v for v in vals if not blank(v)]
    return max(vals) if vals else None


@measure("Traffic Concentration (HHI)")
def _(e, c):
    total = e("Total Records", c)
    if blank(total):
        return None
    s = 0.0
    for t in e.visible_towers(c):
        share = DIVIDE(e("Total Records", replace(c, towers=frozenset([t]))), total)
        s += 0.0 if blank(share) else share ** 2
    return s


# ---- 05 Time Intelligence -----------------------------------------------------------------
def _guard(e, c):
    lo = e.MIN_DATE(c)
    return lo is not None and lo <= e.last


def _shift_measure(base, shift):
    def fn(e, c):
        if not _guard(e, c):
            return None
        return e(base, shift(e, c))
    return fn


def _pct(cur_name, prior_name):
    def fn(e, c):
        cur, prior = e(cur_name, c), e(prior_name, c)
        if blank(cur) or blank(prior):
            return None
        return DIVIDE(cur - prior, prior)
    return fn


def _bps(cur_name, prior_name):
    def fn(e, c):
        cur, prior = e(cur_name, c), e(prior_name, c)
        if blank(cur) or blank(prior):
            return None
        return (cur - prior) * 10000
    return fn


def _end(e, c):
    return min(e.MAX_DATE(c), e.last)


def _rolling(base):
    def fn(e, c):
        end = _end(e, c)
        if not (_guard(e, c) and end - 6 >= e.first):
            return None
        return e(base, e.with_dates(c, range(end - 6, end + 1)))
    return fn


MEASURES["Records Prior Day"] = _shift_measure("Total Records", lambda e, c: e.dateadd_days(c, -1))
MEASURES["Records DoD %"] = _pct("Total Records", "Records Prior Day")
MEASURES["Records Same Day LW"] = _shift_measure("Total Records", lambda e, c: e.dateadd_days(c, -7))
MEASURES["Records WoW %"] = _pct("Total Records", "Records Same Day LW")
MEASURES["Records Rolling 7D"] = _rolling("Total Records")
MEASURES["Drop Rate Prior Day"] = _shift_measure("Drop Rate", lambda e, c: e.dateadd_days(c, -1))
MEASURES["Drop Rate DoD (bps)"] = _bps("Drop Rate", "Drop Rate Prior Day")
MEASURES["Drop Rate Same Day LW"] = _shift_measure("Drop Rate", lambda e, c: e.dateadd_days(c, -7))
MEASURES["Drop Rate WoW (bps)"] = _bps("Drop Rate", "Drop Rate Same Day LW")
MEASURES["Drop Rate Rolling 7D"] = _rolling("Drop Rate")
MEASURES["Records MoM %"] = _pct("Total Records", "Records Same Period LM")


@measure("Records WTD")
def _(e, c):
    if not _guard(e, c):
        return None
    end = _end(e, c)
    week_start = end - _from_ord(end).weekday()
    return e("Total Records", e.with_dates(c, range(week_start, end + 1)))


@measure("Records MTD")
def _(e, c):
    if not _guard(e, c):
        return None
    mx = _from_ord(e.MAX_DATE(c))
    return e("Total Records", e.with_dates(c, range(_ord(mx.replace(day=1)), _ord(mx) + 1)))


@measure("Records Same Period LM")
def _(e, c):
    if not _guard(e, c):
        return None
    last = _from_ord(e.last)
    y, m = (last.year, last.month - 1) if last.month > 1 else (last.year - 1, 12)
    cutoff = _ord(dt.date(y, m, min(last.day, calendar.monthrange(y, m)[1])))
    shifted = e.dateadd_months(c, -1)
    return e("Total Records", e.with_dates(shifted, {d for d in shifted.dates if d <= cutoff}))


@measure("Records Cumulative")
def _(e, c):
    if not _guard(e, c):
        return None
    end = _end(e, c)
    return e("Total Records", e.with_dates(c, [d for d in e.all_dates_set if d <= end]))


@measure("Hour of Day Index")
def _(e, c):
    return DIVIDE(e("Avg Records per Hour", c), e("Avg Records per Hour", e.remove_times(c)))


@measure("Weekend vs Weekday Volume %")
def _(e, c):
    we = e("Avg Records per Day", replace(c, dates=_inter(e.visible_dates(c), e.weekend), date_filtered=True))
    wd = e("Avg Records per Day", replace(c, dates=_inter(e.visible_dates(c), e.weekday), date_filtered=True))
    return DIVIDE(sub(we, wd), wd)


# ---- 06 Forecast & Capacity ---------------------------------------------------------------
def _hist(c):
    return replace(c, f_future=_inter(c.f_future, {"No"}))


def _future_all_time(e, c):
    return replace(e.remove_times(e.remove_dates(c)), f_future=frozenset({"Yes"}))


@measure("Forecast Records")
def _(e, c):
    return e.SUM("forecast", "Forecast", c)


@measure("Forecast Lower Bound")
def _(e, c):
    return e.SUM("forecast", "Forecast Lower", c)


@measure("Forecast Upper Bound")
def _(e, c):
    return e.SUM("forecast", "Forecast Upper", c)


@measure("Forecast Actual Records")
def _(e, c):
    return e.SUM("forecast", "Actual", c)


@measure("Forecast Error")
def _(e, c):
    actual = e.SUM("forecast", "Actual", _hist(c))
    return None if blank(actual) else sub(actual, e.SUM("forecast", "Forecast", _hist(c)))


@measure("Forecast Abs Error")
def _(e, c):
    h = _hist(c)
    mk = e.mask("forecast", h)
    if not mk.any():
        return None
    a = e._arrays["forecast"]
    return float(np.abs(a["Actual"][mk] - a["Forecast"][mk]).sum())


@measure("WAPE")
def _(e, c):
    return DIVIDE(e("Forecast Abs Error", c), e.SUM("forecast", "Actual", _hist(c)))


@measure("MAPE")
def _(e, c):
    h = _hist(c)
    a = e._arrays["forecast"]
    mk = e.mask("forecast", h)
    act, fc = a["Actual"][mk], a["Forecast"][mk]
    keep = act > 0
    if not keep.any():
        return None
    return float(np.mean(np.abs(act[keep] - fc[keep]) / act[keep]))


@measure("Forecast Bias %")
def _(e, c):
    actual = e.SUM("forecast", "Actual", _hist(c))
    fc = e.SUM("forecast", "Forecast", _hist(c))
    return DIVIDE(sub(fc, actual), actual)


@measure("Interval Coverage %")
def _(e, c):
    inside = e.COUNTROWS("forecast", replace(c, f_anomaly=_inter(c.f_anomaly, {"Within range"})))
    return DIVIDE(inside, e("History Tower-Hours", c))


@measure("Avg Interval Width")
def _(e, c):
    mk = e.mask("forecast", c)
    if not mk.any():
        return None
    a = e._arrays["forecast"]
    return float(np.mean(a["Forecast Upper"][mk] - a["Forecast Lower"][mk]))


@measure("Prophet Next 7D (Reference)")
def _(e, c):
    return e("Forecast Records", _future_all_time(e, c))


@measure("Prophet Busy Hour Load (Reference)")
def _(e, c):
    g = _grouped(e, "forecast", ["Date", "Time Key"], "Forecast Upper", _future_all_time(e, c))
    return None if g is None else float(g.max())


@measure("Capacity per Hour (Max-Hour Baseline)")
def _(e, c):
    observed = e("Busy Hour Records", e.remove_times(e.remove_dates(c)))
    return None if blank(observed) else observed * e("Capacity Multiplier Value", c)


@measure("ETS Forecast Records")
def _(e, c):
    return e.SUM("ets", "ETS Forecast", c)


@measure("ETS Lower Bound")
def _(e, c):
    return e.SUM("ets", "ETS Lower", c)


@measure("ETS Upper Bound")
def _(e, c):
    return e.SUM("ets", "ETS Upper", c)


@measure("Forecast Next 7D")
def _(e, c):
    return e.SUM("ets", "ETS Forecast", e.remove_times(e.remove_dates(c)))


@measure("Forecast Busy Hour Load")
def _(e, c):
    g = _grouped(e, "ets", ["Date", "Time Key"], "ETS Upper", e.remove_times(e.remove_dates(c)))
    return None if g is None else float(g.max())


@measure("Capacity per Hour")
def _(e, c):
    base = e.SUM("scorecard", "Clean P99 Hour", c)
    return None if blank(base) else base * e("Capacity Multiplier Value", c)


@measure("Capacity Utilisation %")
def _(e, c):
    return DIVIDE(e("Forecast Busy Hour Load", c), e("Capacity per Hour", c))


@measure("Capacity Headroom %")
def _(e, c):
    cap = e("Capacity per Hour", c)
    return DIVIDE(sub(cap, e("Forecast Busy Hour Load", c)), cap)


# ---- 07 Anomaly Detection -----------------------------------------------------------------
ANOMALY = {"Above range", "Below range"}


def _anom_count(types):
    def fn(e, c):
        n = e.COUNTROWS("forecast", replace(c, f_anomaly=_inter(c.f_anomaly, types)))
        if blank(e("History Tower-Hours", c)):
            return None
        return 0 if blank(n) else n
    return fn


MEASURES["Forecast Band Breaches (Legacy)"] = _anom_count(ANOMALY)
MEASURES["Forecast Band Above-Range (Legacy)"] = _anom_count({"Above range"})
MEASURES["Forecast Band Below-Range (Legacy)"] = _anom_count({"Below range"})


@measure("Anomaly Rate %")
def _(e, c):
    return DIVIDE(e("Anomaly Hours", c), e("History Tower-Hours", c))


@measure("Forecast Band Importance (Legacy)")
def _(e, c):
    return e.SUM("forecast", "Anomaly Importance", c)


@measure("Avg Forecast Band Severity (Legacy)")
def _(e, c):
    return DIVIDE(e("Forecast Band Importance (Legacy)", c), e("Forecast Band Breaches (Legacy)", c))


@measure("Forecast Band Breach Rate % (Legacy)")
def _(e, c):
    return DIVIDE(e("Forecast Band Breaches (Legacy)", c), e("History Tower-Hours", c))


def _consensus(e, c, extra=None):
    """Mask of consensus rows in the Anomaly Log for the context, optionally AND another flag condition."""
    mk = e.mask("anomaly_log", c) & e._arrays["anomaly_log"]["Consensus"].astype(bool)
    if extra is not None:
        mk &= extra
    return mk


def _guarded_count(e, c, mk):
    if blank(e("History Tower-Hours", c)):
        return None
    return int(mk.sum())


@measure("Anomaly Hours")
def _(e, c):
    return _guarded_count(e, c, _consensus(e, c))


@measure("Towers with Anomalies")
def _(e, c):
    if blank(e("History Tower-Hours", c)):
        return None
    return len(set(e._arrays["anomaly_log"]["Tower ID"][_consensus(e, c)]))


@measure("Last Anomaly Time")
def _(e, c):
    mk = _consensus(e, c)
    if not mk.any():
        return None
    a = e._arrays["anomaly_log"]
    v = (a["Date"][mk] * 1440 + a["Time Key"][mk]).max()
    return dt.datetime.combine(_from_ord(v // 1440), dt.time()) + dt.timedelta(minutes=int(v % 1440))


@measure("Logged Incidents")
def _(e, c):
    return e.COUNTROWS("incidents", c)


# ---- 08 Statistics ------------------------------------------------------------------------
Z = 1.96


def _wilson(e, c, sign):
    n, p = e("Total Records", c), e("Drop Rate", c)
    if blank(n) or n <= 0:
        return None
    p = 0.0 if blank(p) else p
    denom = 1 + Z ** 2 / n
    centre = (p + Z ** 2 / (2 * n)) / denom
    half = Z * math.sqrt(p * (1 - p) / n + Z ** 2 / (4 * n ** 2)) / denom
    return centre + sign * half


MEASURES["Drop Rate CI Lower"] = lambda e, c: _wilson(e, c, -1)
MEASURES["Drop Rate CI Upper"] = lambda e, c: _wilson(e, c, +1)


@measure("p-Chart Centre Line")
def _(e, c):
    return e("Drop Rate", e.base)


def _se(e, c):
    p_bar, n = e("p-Chart Centre Line", c), e("Total Records", c)
    if blank(n) or n <= 0:
        return None, None, None
    p_bar = 0.0 if blank(p_bar) else p_bar
    return p_bar, n, math.sqrt(p_bar * (1 - p_bar) / n)


@measure("p-Chart UCL")
def _(e, c):
    p_bar, n, se = _se(e, c)
    return None if n is None else p_bar + 3 * se


@measure("p-Chart LCL")
def _(e, c):
    p_bar, n, se = _se(e, c)
    return None if n is None else max(0, p_bar - 3 * se)


@measure("Out of Control Flag")
def _(e, c):
    rate = e("Drop Rate", c)
    if blank(rate):
        return None
    ucl, lcl = e("p-Chart UCL", c), e("p-Chart LCL", c)
    return 1 if (not blank(ucl) and rate > ucl) or (not blank(lcl) and rate < lcl) else 0


@measure("Drop Rate Z-Score")
def _(e, c):
    p_bar, n, se = _se(e, c)
    if n is None:
        return None
    return DIVIDE(sub(e("Drop Rate", c), p_bar), se)


def _tower_hours(e, c):
    return _grouped(e, "hourly", ["Tower ID", "Date", "Time Key"], "Records", c)


@measure("Hourly Records Std Dev")
def _(e, c):
    g = _tower_hours(e, c)
    if g is None:
        return None
    if len(g) < 2:
        return float("nan")  # DAX STDEVX.S over a single value returns NaN, not BLANK
    return float(np.std(g.to_numpy(dtype=float), ddof=1))


@measure("Hourly Records Mean")
def _(e, c):
    g = _tower_hours(e, c)
    return None if g is None else float(g.mean())


@measure("Hourly Records CV")
def _(e, c):
    return DIVIDE(e("Hourly Records Std Dev", c), e("Hourly Records Mean", c))


@measure("Hourly Records Median")
def _(e, c):
    g = _tower_hours(e, c)
    return None if g is None else float(np.median(g.to_numpy(dtype=float)))


# ---- 09 Signalling (PCMD) -----------------------------------------------------------------
@measure("PCMD Procedures")
def _(e, c):
    return e.SUM("signalling", "Procedures", c)


@measure("Avg Procedure Duration (ms)")
def _(e, c):
    return DIVIDE(e.SUM("signalling", "Total Duration ms", c), e("PCMD Procedures", c))


@measure("Avg Hourly P95 Duration (ms)")
def _(e, c):
    mk = e.mask("signalling", c)
    if not mk.any():
        return None
    a = e._arrays["signalling"]
    return DIVIDE(float((a["P95 Duration ms"][mk] * a["Procedures"][mk]).sum()), e("PCMD Procedures", c))


@measure("Peak Hourly P95 Duration (ms)")
def _(e, c):
    v = e.col("signalling", "P95 Duration ms", c)
    return None if len(v) == 0 else float(v.max())


@measure("Slow Procedures")
def _(e, c):
    return e.SUM("signalling", "Slow Procedures", c)


@measure("Slow Procedure Rate")
def _(e, c):
    return DIVIDE(e("Slow Procedures", c), e("PCMD Procedures", c))


# ---- 00 Narrative -------------------------------------------------------------------------
@measure("Data Coverage Text")
def _(e, c):
    towers = e("Active Towers", Ctx())
    return (f"Data: {FORMAT(e('First Data Date', c), 'dd mmm yyyy')} to {FORMAT(e('Last Data Date', c), 'dd mmm yyyy')}"
            f" | {FORMAT(towers, '0')} towers | simulated data")


@measure("Headline Reliability Text")
def _(e, c):
    rate = e("Drop Rate", c)
    wow = e("Drop Rate WoW (bps)", c) if len(e.visible_dates(c)) == 1 else None
    if blank(rate):
        return "No network data in this selection."
    text = "Drop rate " + FORMAT(rate, "0.00%")
    if not blank(wow):
        text += " (" + FORMAT(wow, "+#,##0;-#,##0;0") + " bps vs same day last week)"
    worst = e("Worst Tower", c)
    return text + ". Highest: " + ("" if blank(worst) else worst) + " at " + FORMAT(e("Worst Tower Drop Rate", c), "0.00%") + "."


@measure("Anomaly Status Text")
def _(e, c):
    n = e("Anomaly Hours", c)
    if blank(n):
        return "No network history in this selection."
    return (FORMAT(n, "#,##0") + " consensus anomaly tower-hours (" + FORMAT(e("Anomaly Rate %", c), "0.0%") + "): "
            + FORMAT(e("High-Severity Anomalies", c), "#,##0") + " high and " + FORMAT(e("Medium-Severity Anomalies", c), "#,##0")
            + " medium severity.")


# ---- 07 Anomaly Detection: consensus detector set (Phase 4) ---------------------------------
def _flag(e, name):
    return e._arrays["anomaly_log"][name].astype(bool)


def _sev(level):
    """Consensus rows with KEEPFILTERS(Severity = level)."""
    def fn(e, c):
        return _guarded_count(e, c, _consensus(e, replace(c, a_severity=_inter(c.a_severity, {level}))))
    return fn


MEASURES["High-Severity Anomalies"] = _sev("High")
MEASURES["Medium-Severity Anomalies"] = _sev("Medium")
MEASURES["Volume Anomalies"] = lambda e, c: _guarded_count(e, c, _consensus(e, c, _flag(e, "Volume Flag")))
MEASURES["Reliability Anomalies"] = lambda e, c: _guarded_count(e, c, _consensus(e, c, _flag(e, "Drop Rate Flag") | _flag(e, "CUSUM Flag")))
MEASURES["Signalling Anomalies"] = lambda e, c: _guarded_count(e, c, _consensus(e, c, _flag(e, "Signalling Flag")))
MEASURES["Detector Flags (Any)"] = lambda e, c: _guarded_count(e, c, e.mask("anomaly_log", c))
MEASURES["Incident-Matched Anomalies"] = lambda e, c: _guarded_count(
    e, c, _consensus(e, c, ~pd.isna(e._arrays["anomaly_log"]["Ground Truth Incident"])))
MEASURES["Anomaly Precision %"] = lambda e, c: DIVIDE(e("Incident-Matched Anomalies", c), e("Anomaly Hours", c))


# ---- 10 Python Analytics -------------------------------------------------------------------
def _sc(e, c, col):
    return e.col("scorecard", col, c)


def _avg(v):
    return None if len(v) == 0 else float(np.mean(v))


def _selected(v):
    u = set(v)
    return next(iter(u)) if len(u) == 1 else None


MEASURES["Tower Risk Score"] = lambda e, c: _avg(_sc(e, c, "Risk Score"))
MEASURES["Tower Risk Tier"] = lambda e, c: _selected(_sc(e, c, "Risk Tier"))
MEASURES["High-Risk Towers"] = lambda e, c: int((_sc(e, c, "Risk Tier") == "High").sum())
MEASURES["Medium-Risk Towers"] = lambda e, c: int((_sc(e, c, "Risk Tier") == "Medium").sum())
MEASURES["Load-Adjusted Reliability Gap"] = lambda e, c: _avg(_sc(e, c, "Reliability Gap"))
MEASURES["Recent Drop Trend (pp)"] = lambda e, c: _avg(_sc(e, c, "Drop Trend pp"))
MEASURES["Recommended Actions"] = lambda e, c: (max(_sc(e, c, "Recommended Actions")) if len(e.visible_towers(c)) == 1 and len(_sc(e, c, "Recommended Actions")) else None)
MEASURES["Capacity Status"] = lambda e, c: _selected(_sc(e, c, "Capacity Status"))
MEASURES["Towers on Capacity Watch"] = lambda e, c: int((_sc(e, c, "Capacity Status Sort") <= 2).sum())


@measure("Next Maintenance Window")
def _(e, c):
    mk = e.mask("maintenance", c) & (e._arrays["maintenance"]["Window Rank"] == 1)
    if len(e.visible_towers(c)) != 1 or not mk.any():
        return None
    start = pd.Timestamp(e._arrays["maintenance"]["Window Start"][mk].min())
    end = pd.Timestamp(e._arrays["maintenance"]["Window End"][mk].min())
    return FORMAT(start, "ddd dd mmm hh:nn") + " - " + FORMAT(end, "hh:nn")


def _models(e, c):
    return e._arrays["models"], e.mask("models", c)


MEASURES["Best Model WAPE"] = lambda e, c: float(e._arrays["models"]["WAPE"].min())
MEASURES["Best Forecast Model"] = lambda e, c: max(e._arrays["models"]["Model"][e._arrays["models"]["Model Rank"] == 1])
MEASURES["Model WAPE"] = lambda e, c: (lambda a, m: float(a["WAPE"][m][0]) if m.sum() == 1 else None)(*_models(e, c))
MEASURES["Model Peak Coverage"] = lambda e, c: (lambda a, m: float(a["Peak Coverage"][m][0]) if m.sum() == 1 else None)(*_models(e, c))
MEASURES["Hypotheses Supported"] = lambda e, c: int((e.col("verdicts", "Verdict", c) == "Supported").sum())
MEASURES["Hypotheses Partly Supported"] = lambda e, c: int((e.col("verdicts", "Verdict", c) == "Partly Supported").sum())
MEASURES["Hypotheses Rejected"] = lambda e, c: int((e.col("verdicts", "Verdict", c) == "Rejected").sum())


def _detector_value(name, column):
    def fn(e, c):
        a = e._arrays["detectors"]
        return float(a[column][a["Detector"] == name][0])
    return fn


MEASURES["Consensus Detector Precision"] = _detector_value("Consensus", "Precision")
MEASURES["Legacy Detector Precision"] = _detector_value("Forecast interval (current)", "Precision")


def _per_detector(column):
    def fn(e, c):
        m = e.mask("detectors", c)
        return float(e._arrays["detectors"][column][m][0]) if m.sum() == 1 else None
    return fn


MEASURES["Detector Precision"] = _per_detector("Precision")
MEASURES["Detector False Flags per Week"] = _per_detector("False Flags per Week")


# ----------------------------------------------------------------------------------------
# 5. Grain evaluation (mirrors SUMMARIZECOLUMNS)
# ----------------------------------------------------------------------------------------


def _fmt_key(v):
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%dT%H:%M:%S")
    if isinstance(v, dt.date):
        return v.strftime("%Y-%m-%dT00:00:00")
    return str(v)


class GrainRunner:
    """Turns a grain definition (group-by columns + query filters) into rows of filter contexts."""

    def __init__(self, engine: Engine):
        self.e = engine

    def _column_values(self, col, base: Ctx):
        e, m = self.e, self.e.m
        if col == "'Tower'[Tower]":
            return [(name, {"towers": frozenset([e.tower_id[name]]), "tower_col_filtered": True})
                    for name in sorted(e.tower_id) if base.towers is None or e.tower_id[name] in base.towers]
        if col.startswith("'Date'["):
            attr = col[len("'Date'["):-1]
            vis = e.visible_dates(base)
            out = []
            series = m.dates.set_index("Date")
            values = sorted(set(m.dates["Date"] if attr == "Date" else m.dates[attr]))
            for v in values:
                ds = {v} if attr == "Date" else set(int(x) for x in series.index[series[attr] == v])
                ds &= vis
                if ds:
                    key = _from_ord(v) if attr in ("Date", "Week Start") else v
                    out.append((key, {"dates": frozenset(ds), "date_filtered": True}))
            return out
        if col.startswith("'Time'["):
            attr = col[len("'Time'["):-1]
            out = []
            for v in sorted(set(m.times[attr])):
                keys = frozenset(int(k) for k in m.times.loc[m.times[attr] == v, "Time Key"])
                out.append((v, {"times": keys, "time_filtered": True}))
            return out
        if col == "'Tower Scorecard'[Risk Tier]":
            sc = m.scorecard
            return [(v, {"tier_towers": frozenset(sc.loc[sc["Risk Tier"] == v, "Tower ID"])}) for v in sorted(set(sc["Risk Tier"]))]
        simple = {"'Signalling Hourly'[Procedure]": ("signalling", "Procedure", "s_procedure"),
                  "'Forecast Hourly'[Anomaly Type]": ("forecast", "Anomaly Type", "f_anomaly"),
                  "'Anomaly Log'[Severity]": ("anomaly_log", "Severity", "a_severity"),
                  "'Hypothesis Verdicts'[Verdict]": ("verdicts", "Verdict", "verdict"),
                  "'Detector Scorecard'[Detector]": ("detectors", "Detector", "detector"),
                  "'Forecast Model Summary'[Model]": ("models", "Model", "model_sel")}
        if col in simple:
            table, c, field_name = simple[col]
            return [(v, {field_name: frozenset([v])}) for v in sorted(set(getattr(m, table)[c]))]
        raise KeyError(col)

    def rows(self, group_by, base: Ctx):
        if group_by == ["'Call Outcomes Hourly'[Service Type]", "'Call Outcomes Hourly'[Status]"]:
            combos = self.e.m.outcomes[["Service Type", "Status"]].drop_duplicates().sort_values(["Service Type", "Status"])
            return [((s, st), replace(base, c_service=frozenset([s]), c_status=frozenset([st])))
                    for s, st in combos.itertuples(index=False)]
        if group_by == ["'Metric Selector'[Metric Selector]", "'Metric Selector'[Metric Selector Fields]"]:
            return [((label, fields), replace(base, metric=frozenset([label]))) for label, fields in sorted(self.e.m.metric_selector)]
        out = [((), base)]
        for col in group_by:
            new = []
            for key, ctx in out:
                for v, upd in self._column_values(col, base):
                    merged = dict(upd)
                    for k in ("dates", "times", "towers", "tier_towers"):
                        if k in merged and getattr(ctx, k) is not None:
                            merged[k] = getattr(ctx, k) & merged[k]
                    new.append((key + (v,), replace(ctx, **merged)))
            out = new
        return out


def parse_filters(engine: Engine, filters) -> Ctx:
    base = Ctx()
    for f in filters:
        if "'Drop Rate Threshold'" in f:
            val = float(f.split("{")[1].split("}")[0])
            base = replace(base, threshold=frozenset([val]))
        elif "'Capacity Multiplier'" in f:
            val = float(f.split("{")[1].split("}")[0])
            base = replace(base, multiplier=frozenset([val]))
        elif "'Date'[Date]" in f:
            y, mth, d = [int(x) for x in f.split("DATE (")[1].split(")")[0].split(",")]
            base = replace(base, dates=frozenset([_ord(dt.date(y, mth, d))]), date_filtered=True)
        else:
            raise ValueError(f)
    return base


def evaluate_grain(engine: Engine, grain: dict, measure_names) -> pd.DataFrame:
    base = parse_filters(engine, grain["filters"])
    engine.set_query_base(base)
    runner = GrainRunner(engine)
    key_cols = [g.replace("'", "") for g in grain["groupBy"]]
    records = []
    for key, ctx in runner.rows(grain["groupBy"], base):
        vals = {f"[{n}]": engine(n, ctx) for n in measure_names}
        if all(blank(v) for v in vals.values()):
            continue  # SUMMARIZECOLUMNS drops rows where every measure is BLANK
        row = {k: _fmt_key(v) for k, v in zip(key_cols, key)}
        row.update(vals)
        records.append(row)
    # dtype=object keeps BLANK (None) distinct from NaN and NaT
    return pd.DataFrame(records, columns=key_cols + [f"[{n}]" for n in measure_names], dtype=object)
