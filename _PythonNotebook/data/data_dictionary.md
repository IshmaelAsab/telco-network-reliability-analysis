# Data Dictionary — `_PythonNotebook/data/`

Built by `01_data_preparation.ipynb` from `data/gold/` with the Power Query rules validated in Phase 2. All timestamps are UTC.

## network_hourly.parquet
8,064 rows

| Column | Type | Description |
|---|---|---|
| Date | datetime64[us] | Calendar day (UTC). |
| Timestamp | datetime64[us] | Start of the minute or hour window (UTC). |
| Time Key | int64 | Minute of day, 0-1439. |
| Tower ID | str | Tower GUID from the network feed. |
| Answered | int64 | Answered CDR events. |
| Dropped | int64 | Dropped CDR events. |
| Missed | int64 | Missed CDR events. |
| Calls | int64 | Voice call events. |
| Texts | int64 | Text events. |
| Records | int64 | All CDR events. |
| Hour | int64 | Hour of day 0-23. |
| Daypart | str | Morning 06-11, Afternoon 12-16, Evening 17-21, Night 22-05. |
| Period | str | Peak = 17:00-21:59, otherwise Off-peak. |
| Day Name | str | Weekday name. |
| Day Type | str | Weekday or Weekend. |
| Tower | str | Tower name (city). |

## network_minute.parquet
401,308 rows

| Column | Type | Description |
|---|---|---|
| Date | datetime64[us] | Calendar day (UTC). |
| Timestamp | datetime64[us] | Start of the minute or hour window (UTC). |
| Time Key | int64 | Minute of day, 0-1439. |
| Tower ID | str | Tower GUID from the network feed. |
| Answered | int64 | Answered CDR events. |
| Dropped | int64 | Dropped CDR events. |
| Missed | int64 | Missed CDR events. |
| Calls | int64 | Voice call events. |
| Texts | int64 | Text events. |
| Records | int64 | All CDR events. |
| Hour | int64 | Hour of day 0-23. |
| Daypart | str | Morning 06-11, Afternoon 12-16, Evening 17-21, Night 22-05. |
| Period | str | Peak = 17:00-21:59, otherwise Off-peak. |
| Day Name | str | Weekday name. |
| Day Type | str | Weekday or Weekend. |
| Tower | str | Tower name (city). |

## network_daily.parquet
336 rows

| Column | Type | Description |
|---|---|---|
| Date | datetime64[us] | Calendar day (UTC). |
| Tower ID | str | Tower GUID from the network feed. |
| Records | int64 | All CDR events. |
| Day Name | str | Weekday name. |
| Day Type | str | Weekday or Weekend. |
| Tower | str | Tower name (city). |

## forecast_hourly.parquet
9,072 rows

| Column | Type | Description |
|---|---|---|
| Date | datetime64[us] | Calendar day (UTC). |
| Timestamp | datetime64[us] | Start of the minute or hour window (UTC). |
| Time Key | int64 | Minute of day, 0-1439. |
| Tower ID | str | Tower GUID from the network feed. |
| Actual | float64 | Actual hourly records (blank for forecast hours). |
| Forecast | float64 | Prophet point forecast, 4 dp. |
| Forecast Lower | float64 | Lower 95% bound, 4 dp. |
| Forecast Upper | float64 | Upper 95% bound, 4 dp. |
| Is Future | str | Yes for forecast-horizon hours. |
| Anomaly Type | str | Above range / Below range / Within range / Future. |
| Anomaly Importance | float64 | Records beyond the nearest bound. |
| Hour | int64 | Hour of day 0-23. |
| Daypart | str | Morning 06-11, Afternoon 12-16, Evening 17-21, Night 22-05. |
| Period | str | Peak = 17:00-21:59, otherwise Off-peak. |
| Day Name | str | Weekday name. |
| Day Type | str | Weekday or Weekend. |
| Tower | str | Tower name (city). |

## call_outcomes_hourly.parquet
39,949 rows

| Column | Type | Description |
|---|---|---|
| Date | datetime64[us] | Calendar day (UTC). |
| Timestamp | datetime64[us] | Start of the minute or hour window (UTC). |
| Time Key | int64 | Minute of day, 0-1439. |
| Tower ID | str | Tower GUID from the network feed. |
| Status | str | Answered, Dropped or Missed. |
| Service Type | str | Call or Text. |
| Records | int64 | All CDR events. |
| Total Duration Seconds | int64 | Sum of event durations (s). |
| Hour | int64 | Hour of day 0-23. |
| Daypart | str | Morning 06-11, Afternoon 12-16, Evening 17-21, Night 22-05. |
| Period | str | Peak = 17:00-21:59, otherwise Off-peak. |
| Day Name | str | Weekday name. |
| Day Type | str | Weekday or Weekend. |
| Tower | str | Tower name (city). |

## signalling_hourly.parquet
24,191 rows

| Column | Type | Description |
|---|---|---|
| Date | datetime64[us] | Calendar day (UTC). |
| Timestamp | datetime64[us] | Start of the minute or hour window (UTC). |
| Time Key | int64 | Minute of day, 0-1439. |
| Tower ID | str | Tower GUID from the network feed. |
| Procedure | str | PCMD procedure label. |
| Procedures | int64 | Procedure count. |
| Total Duration ms | float64 | Sum of procedure durations (ms). |
| P95 Duration ms | float64 | Hourly 95th percentile duration (ms). |
| Slow Procedures | int64 | Procedures over 500 ms. |
| Hour | int64 | Hour of day 0-23. |
| Daypart | str | Morning 06-11, Afternoon 12-16, Evening 17-21, Night 22-05. |
| Period | str | Peak = 17:00-21:59, otherwise Off-peak. |
| Day Name | str | Weekday name. |
| Day Type | str | Weekday or Weekend. |
| Tower | str | Tower name (city). |

## incidents.parquet
4 rows

| Column | Type | Description |
|---|---|---|
| Incident ID | str | Injected incident id. |
| Tower ID | str | Tower GUID from the network feed. |
| Incident Type | str | Incident category. |
| Start | datetime64[us] | Incident start. |
| End | datetime64[us] | Incident end. |
| Description | str | What was injected. |
| Expected Signature | str | How the incident should show in the data. |
| Tower | str | Tower name (city). |

## towers.parquet
6 rows

| Column | Type | Description |
|---|---|---|
| Tower ID | str | Tower GUID from the network feed. |
| Tower | str | Tower name (city). |
| City | str | City. |
