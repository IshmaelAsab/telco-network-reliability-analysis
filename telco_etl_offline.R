# ==============================================================================
# TELECOM NETWORK RELIABILITY ANALYTICS - OFFLINE ETL PIPELINE (R SCRIPT - V3)
# Architecture: Raw Data (Bronze) -> Clean & Enriched Data (Silver) -> Gold Aggregates
#
# V3 changes (Phase 1, step 1.0 - approved 7 Nov 2026):
#   - 8-week window (1 Apr - 26 May 2023) instead of 15 days
#   - Tower-specific size, weekly profile (business / leisure / neutral) and growth
#   - Smooth intraday demand curve (morning ramp, evening peak)
#   - Drop probability depends on tower, load (congestion), service type and incidents
#   - Realistic durations: dropped calls are cut short, texts are short
#   - PCMD procedure duration rises with load, failed calls and signalling incidents
#   - Four injected incidents with a ground-truth log (data/gold/incident_log.csv)
#   - A small share of bad bronze rows so the silver quality rules have work to do
#   - Two new gold extracts: cdr_status_type_hour_gold.csv, pcmd_stream_hour_gold.csv
#
# Output file names and columns of the original bronze/silver/gold files are unchanged.
# Set REGENERATE_BRONZE <- FALSE to rebuild silver/gold from existing bronze files.
# ==============================================================================

suppressPackageStartupMessages({
  if (!require("data.table")) install.packages("data.table", repos = "https://cloud.r-project.org")
  if (!require("lubridate"))  install.packages("lubridate",  repos = "https://cloud.r-project.org")
  library(data.table)
  library(lubridate)
})

REGENERATE_BRONZE <- TRUE
START_DT <- as.POSIXct("2023-04-01 00:00:00", tz = "UTC")
END_DT   <- as.POSIXct("2023-05-26 23:59:00", tz = "UTC")
SLOW_PROCEDURE_MS <- 500   # threshold for "slow" signalling procedures in PCMD gold

cat("=========================================================\n")
cat(" Telecom Reliability Offline ETL Pipeline (R v3)\n")
cat("=========================================================\n\n")

for (d in c("data/bronze", "data/silver", "data/gold")) {
  if (!dir.exists(d)) { dir.create(d, recursive = TRUE); cat(sprintf("[INIT] Created %s\n", d)) }
}

# ------------------------------------------------------------------------------
# Static tower reference data + simulation profile per tower
# ------------------------------------------------------------------------------
get_static_tower_data <- function() {
  data.table(
    GlobalID  = c('{B8F4712B-F69B-40B2-BB38-0D6974424723}',
                  '{FA3B325C-25E1-42A5-8409-150E46FF3DF1}',
                  '{8C6DB461-40EB-4811-9151-C4118189BB0E}',
                  '{C128458D-A8A7-4C3B-A22A-6685F4DABA17}',
                  '{8C3D0E39-4470-4E0B-97FB-EA351DC4FD71}',
                  '{2630449E-8710-4134-B1C6-327EAE1978AB}'),
    City      = c('San Jose', 'San Francisco', 'Oakland', 'Los Angeles', 'San Diego', 'Sacramento'),
    County    = c('Santa Clara', 'San Francisco', 'Alameda', 'Los Angeles', 'San Diego', 'Sacramento'),
    State     = c('CA', 'CA', 'CA', 'CA', 'CA', 'CA'),
    Latitude  = c(37.3382, 37.7749, 37.8044, 34.0522, 32.7157, 38.5816),
    Longitude = c(-121.8863, -122.4194, -122.2712, -118.2437, -117.1611, -121.4944)
  )
}

tower_profile <- data.table(
  City       = c('San Jose', 'San Francisco', 'Oakland', 'Los Angeles', 'San Diego', 'Sacramento'),
  base_rate  = c(6.0, 7.5, 5.0, 9.0, 6.5, 3.5),     # events per minute at the daily peak
  profile    = c('business', 'business', 'neutral', 'leisure', 'leisure', 'neutral'),
  base_drop  = c(0.030, 0.025, 0.045, 0.035, 0.020, 0.030),
  base_miss  = c(0.040, 0.035, 0.045, 0.040, 0.038, 0.050),
  growth_day = c(0.0030, 0.0040, 0.0010, 0.0035, 0.0025, 0.0015)
)

# Injected incidents (ground truth)
incidents <- data.table(
  incident_id = c("INC-01", "INC-02", "INC-03", "INC-04"),
  City        = c("San Jose", "Oakland", "Sacramento", "Los Angeles"),
  incident_type = c("Signalling slowdown", "Site outage", "Gradual degradation", "Flash crowd"),
  start_ts    = as.POSIXct(c("2023-04-24 00:00:00", "2023-05-09 14:00:00", "2023-05-12 00:00:00", "2023-05-20 17:00:00"), tz = "UTC"),
  end_ts      = as.POSIXct(c("2023-04-25 23:59:59", "2023-05-09 17:59:59", "2023-05-18 23:59:59", "2023-05-20 21:59:59"), tz = "UTC"),
  description = c("Control-plane procedures take ~3x longer; drop rate rises moderately.",
                  "Traffic collapses to ~5% of normal for 4 hours; remaining calls drop heavily.",
                  "Drop rate climbs steadily over 7 days, then is fixed on 19 May.",
                  "Event traffic at 2.5x normal for 5 hours; congestion drives drops."),
  expected_signature = c("PCMD duration spike; drop rate up; volume normal",
                         "Below-range volume anomaly; drop rate spike",
                         "Drop-rate change point / SPC trend; volume normal",
                         "Above-range volume anomaly; drop rate spike")
)

logit     <- function(p) log(p / (1 - p))
inv_logit <- function(x) 1 / (1 + exp(-x))

# Intraday demand shape in [~0.15, 1]: overnight trough, morning ramp, evening peak
intraday <- function(h) {
  s <- 0.15 + 0.55 * exp(-((h - 11.5) / 3.2)^2) + 0.85 * exp(-((h - 19.0) / 2.6)^2)
  pmin(s, 1)
}

# Weekly multiplier by profile; wday: 1 = Monday ... 7 = Sunday
weekly <- function(profile, wday) {
  fifelse(profile == "business", c(1.00, 1.02, 1.03, 1.02, 0.97, 0.70, 0.60)[wday],
  fifelse(profile == "leisure",  c(0.90, 0.88, 0.90, 0.93, 1.02, 1.20, 1.15)[wday],
                                 c(1.00, 1.00, 1.00, 1.00, 1.00, 0.93, 0.90)[wday]))
}

# ------------------------------------------------------------------------------
# 1. BRONZE: simulate raw CDR and PCMD streams
# ------------------------------------------------------------------------------
bronze_cdr_path  <- "data/bronze/cdr_stream_bronze.csv"
bronze_pcmd_path <- "data/bronze/pcmd_stream_bronze.csv"

if (REGENERATE_BRONZE || !file.exists(bronze_cdr_path) || !file.exists(bronze_pcmd_path)) {
  cat("[BRONZE] Simulating raw streams (8 weeks, 6 towers)...\n")
  set.seed(42)
  towers <- merge(get_static_tower_data(), tower_profile, by = "City")

  grid <- CJ(minute = seq(START_DT, END_DT, by = "1 min"), GlobalID = towers$GlobalID)
  grid <- merge(grid, towers[, .(GlobalID, City, base_rate, profile, base_drop, base_miss, growth_day)], by = "GlobalID")
  grid[, `:=`(h = hour(minute) + minute(minute) / 60,
              wday = wday(minute, week_start = 1),
              day_idx = as.numeric(difftime(as.Date(minute), as.Date(START_DT), units = "days")))]

  # Expected demand (lambda) and utilisation vs nominal capacity (1.25 x peak rate)
  grid[, lambda := base_rate * intraday(h) * weekly(profile, wday) * (1 + growth_day * day_idx)]
  grid[, inc_volume := 1]
  grid[City == "Oakland"     & minute >= incidents[2, start_ts] & minute <= incidents[2, end_ts], inc_volume := 0.05]
  grid[City == "Los Angeles" & minute >= incidents[4, start_ts] & minute <= incidents[4, end_ts], inc_volume := 2.5]
  grid[, lambda := lambda * inc_volume]
  grid[, util := lambda / (1.25 * base_rate)]
  grid[, n_events := rpois(.N, lambda)]

  # Incident effects on reliability and signalling (logit shifts / multipliers)
  grid[, drop_shift := 0]
  grid[, pcmd_mult := 1]
  grid[City == "San Jose" & minute >= incidents[1, start_ts] & minute <= incidents[1, end_ts], `:=`(drop_shift = 0.8, pcmd_mult = 3)]
  grid[City == "Oakland"  & minute >= incidents[2, start_ts] & minute <= incidents[2, end_ts], drop_shift := 2.5]
  grid[City == "Oakland"  & minute >= incidents[2, start_ts] - 3600 & minute < incidents[2, start_ts], drop_shift := 1.0]
  sac_on <- grid$City == "Sacramento" & grid$minute >= incidents[3, start_ts] & grid$minute <= incidents[3, end_ts]
  grid[sac_on, drop_shift := 1.6 * as.numeric(difftime(minute, incidents[3, start_ts], units = "secs")) /
                             as.numeric(difftime(incidents[3, end_ts], incidents[3, start_ts], units = "secs"))]

  ev <- grid[rep(seq_len(.N), n_events)]
  n  <- nrow(ev)
  cat(sprintf("[BRONZE] %s events simulated\n", format(n, big.mark = ",")))

  ev[, event_ts := minute + sample(0:59, n, replace = TRUE)]
  night <- ev$h < 7

  # Service type: business towers carry more calls by day; nights lean to text
  p_call <- 0.60 + fifelse(ev$profile == "business" & !night, 0.07, 0) - fifelse(night, 0.12, 0)
  ev[, type := fifelse(runif(n) < p_call, "call", "text")]

  # Call outcome: drop depends on tower, load (congestion), type and incidents
  # Congestion: strong up to nominal capacity, then a damped (capped) effect beyond it
  congestion <- 2.2 * (pmin(ev$util, 1) - 0.5) + 0.5 * pmin(pmax(ev$util - 1, 0), 1.5)
  p_drop <- inv_logit(logit(ev$base_drop) + congestion +
                      fifelse(ev$type == "call", 0.25, -0.45) + ev$drop_shift)
  p_miss <- inv_logit(logit(ev$base_miss) + fifelse(night, 0.6, 0) + fifelse(ev$type == "text", -0.8, 0))
  u <- runif(n)
  ev[, status := fifelse(u < p_drop, "dropped", fifelse(u < p_drop + p_miss, "missed", "answered"))]

  # Duration (seconds): calls ~ lognormal (median ~2.5 min); texts short; drops cut short; misses = ring time
  full_call <- pmin(pmax(round(rlnorm(n, log(150), 0.8)), 5), 3600)
  ev[, duration := fifelse(type == "text", as.numeric(sample(1:20, n, replace = TRUE)), full_call)]
  ev[status == "dropped", duration := pmax(1, round(duration * runif(.N, 0.05, 0.6)))]
  ev[status == "missed",  duration := as.numeric(sample(5:35, .N, replace = TRUE))]

  # PCMD: procedure duration (ms) rises with load, failures and signalling incidents
  ev[, ProcedureId := sample(c(11L, 15L, 16L), n, replace = TRUE, prob = c(0.40, 0.35, 0.25))]
  base_ms <- c(`11` = 90, `15` = 130, `16` = 180)[as.character(ev$ProcedureId)]
  ev[, ProcedureDuration := round(10 + rexp(n, 1) * base_ms * (1 + 0.8 * util) *
                                   fifelse(status == "dropped", 1.6, fifelse(status == "missed", 1.2, 1)) * pcmd_mult, 2)]

  ev <- ev[order(event_ts, GlobalID)]
  ts_chr <- format(ev$event_ts, "%Y-%m-%d %H:%M:%S")

  dt_cdr_bronze <- data.table(
    event_ts     = ts_chr,
    towerId      = ev$GlobalID,
    status       = ev$status,
    type         = ev$type,
    origin_phone = sprintf("+1555%07d", sample(1000000:9999999, n, replace = TRUE)),
    target_phone = sprintf("+1555%07d", sample(1000000:9999999, n, replace = TRUE)),
    duration     = as.integer(ev$duration)
  )
  dt_pcmd_bronze <- data.table(
    event_ts          = ts_chr,
    towerId           = ev$GlobalID,
    ProcedureId       = ev$ProcedureId,
    ProcedureDuration = ev$ProcedureDuration,
    UE_id             = sprintf("UE_%05d", sample(10000:99999, n, replace = TRUE))
  )

  # Raw-feed defects (removed by silver rules): missing tower, unknown tower, missing status, bad duration
  bad <- sample(n, 3 * round(n * 0.001))
  k <- length(bad) / 3
  dt_cdr_bronze[bad[1:k], towerId := NA_character_]
  dt_cdr_bronze[bad[(k + 1):(2 * k)], towerId := "{00000000-0000-0000-0000-000000000000}"]
  dt_cdr_bronze[bad[(2 * k + 1):(3 * k)], status := NA_character_]
  bad_p <- sample(n, 2 * round(n * 0.001))
  kp <- length(bad_p) / 2
  dt_pcmd_bronze[bad_p[1:kp], ProcedureDuration := 0]
  dt_pcmd_bronze[bad_p[(kp + 1):(2 * kp)], towerId := NA_character_]

  fwrite(dt_cdr_bronze, bronze_cdr_path)
  fwrite(dt_pcmd_bronze, bronze_pcmd_path)
  rm(ev, grid); invisible(gc())
  cat("[BRONZE] Wrote bronze CDR and PCMD streams\n")
} else {
  cat("[BRONZE] Reading existing bronze files...\n")
  dt_cdr_bronze  <- fread(bronze_cdr_path,  colClasses = list(character = c("origin_phone", "target_phone")))
  dt_pcmd_bronze <- fread(bronze_pcmd_path)
}

# Ground-truth incident log (for anomaly-detection evaluation)
inc_out <- merge(incidents, get_static_tower_data()[, .(City, towerId = GlobalID)], by = "City")
inc_out <- inc_out[order(start_ts), .(incident_id, towerId, City, incident_type,
                                      start_ts = format(start_ts, "%Y-%m-%d %H:%M:%S"),
                                      end_ts = format(end_ts, "%Y-%m-%d %H:%M:%S"),
                                      description, expected_signature)]
fwrite(inc_out, "data/gold/incident_log.csv")

# ------------------------------------------------------------------------------
# 2. SILVER: quality rules + tower enrichment
# ------------------------------------------------------------------------------
cat("[SILVER] Applying quality rules and tower enrichment...\n")
towers <- get_static_tower_data()

dt_cdr_silver <- merge(dt_cdr_bronze[!is.na(towerId) & !is.na(type) & !is.na(status)],
                       towers, by.x = "towerId", by.y = "GlobalID")
dt_cdr_silver <- dt_cdr_silver[order(event_ts, towerId),
  .(event_ts, towerId, status, type, origin_phone, target_phone, duration, City, County, State, Latitude, Longitude)]

dt_pcmd_silver <- merge(dt_pcmd_bronze[!is.na(towerId) & !is.na(ProcedureId) & ProcedureDuration > 0],
                        towers, by.x = "towerId", by.y = "GlobalID")
dt_pcmd_silver <- dt_pcmd_silver[order(event_ts, towerId),
  .(event_ts, towerId, ProcedureId, ProcedureDuration, UE_id, City, County, State, Latitude, Longitude)]

cat(sprintf("[SILVER] CDR  bronze %s -> silver %s (removed %s)\n", format(nrow(dt_cdr_bronze), big.mark = ","),
            format(nrow(dt_cdr_silver), big.mark = ","), format(nrow(dt_cdr_bronze) - nrow(dt_cdr_silver), big.mark = ",")))
cat(sprintf("[SILVER] PCMD bronze %s -> silver %s (removed %s)\n", format(nrow(dt_pcmd_bronze), big.mark = ","),
            format(nrow(dt_pcmd_silver), big.mark = ","), format(nrow(dt_pcmd_bronze) - nrow(dt_pcmd_silver), big.mark = ",")))

fwrite(dt_cdr_silver,  "data/silver/cdr_stream_silver.csv")
fwrite(dt_pcmd_silver, "data/silver/pcmd_stream_silver.csv")

# ------------------------------------------------------------------------------
# 3. GOLD: time-window aggregates
# ------------------------------------------------------------------------------
cat("[GOLD] Building minute / hour / day aggregates...\n")
geo_cols <- c("City", "County", "State", "Latitude", "Longitude")
dt_cdr_silver[, dt_ts := as.POSIXct(event_ts, format = "%Y-%m-%d %H:%M:%S", tz = "UTC")]
dt_cdr_silver[, minute_window := floor_date(dt_ts, "minute")]

dt_minute_gold <- dt_cdr_silver[, .(
  answered = sum(status == "answered"), dropped = sum(status == "dropped"), missed = sum(status == "missed"),
  call = sum(type == "call"), text = sum(type == "text"), totalRecords_CDR = .N,
  Latitude = Latitude[1], Longitude = Longitude[1], City = City[1], County = County[1], State = State[1]
), by = .(date = minute_window, towerId)][order(towerId, date)]
fwrite(dt_minute_gold, "data/gold/cdr_stream_minute_gold.csv")

dt_minute_gold[, hour_window := floor_date(date, "hour")]
dt_hour_gold <- dt_minute_gold[, .(
  dropped = sum(dropped), answered = sum(answered), missed = sum(missed), text = sum(text), call = sum(call),
  totalRecords_CDR = sum(totalRecords_CDR),
  City = City[1], County = County[1], State = State[1], Latitude = Latitude[1], Longitude = Longitude[1]
), by = .(datetime = hour_window, towerId)][order(towerId, datetime)]
fwrite(dt_hour_gold, "data/gold/cdr_stream_hour_gold.csv")

dt_minute_gold[, day_window := as.IDate(date)]
dt_day_gold <- dt_minute_gold[, .(
  dropped = sum(dropped), answered = sum(answered), missed = sum(missed), text = sum(text), call = sum(call),
  totalRecords_CDR = sum(totalRecords_CDR),
  City = City[1], County = County[1], State = State[1], Latitude = Latitude[1], Longitude = Longitude[1]
), by = .(datetime = day_window, towerId)][order(towerId, datetime)]
fwrite(dt_day_gold, "data/gold/cdr_stream_day_gold.csv")

# New gold extract 1: CDR status x type by hour (approved Q2)
dt_cdr_silver[, hour_window := floor_date(dt_ts, "hour")]
dt_status_type <- dt_cdr_silver[, .(
  records = .N, total_duration_s = sum(as.numeric(duration)), avg_duration_s = round(mean(duration), 4)
), by = .(datetime = hour_window, towerId, status, type)][order(towerId, datetime, status, type)]
fwrite(dt_status_type, "data/gold/cdr_status_type_hour_gold.csv")

# New gold extract 2: PCMD by hour and procedure (approved Q2)
dt_pcmd_silver[, hour_window := floor_date(as.POSIXct(event_ts, format = "%Y-%m-%d %H:%M:%S", tz = "UTC"), "hour")]
dt_pcmd_hour <- dt_pcmd_silver[, .(
  procedures = .N,
  total_duration_ms = round(sum(ProcedureDuration), 2),
  avg_duration_ms = round(mean(ProcedureDuration), 4),
  p50_duration_ms = round(as.numeric(quantile(ProcedureDuration, 0.50, type = 7)), 4),
  p95_duration_ms = round(as.numeric(quantile(ProcedureDuration, 0.95, type = 7)), 4),
  slow_procedures = sum(ProcedureDuration > SLOW_PROCEDURE_MS)
), by = .(datetime = hour_window, towerId, ProcedureId)][order(towerId, datetime, ProcedureId)]
fwrite(dt_pcmd_hour, "data/gold/pcmd_stream_hour_gold.csv")

cat("[GOLD] Saved minute, hour, day, status-type-hour, PCMD-hour gold files and incident_log.csv\n")

# ------------------------------------------------------------------------------
# 4. Reconciliation checks
# ------------------------------------------------------------------------------
stopifnot(sum(dt_minute_gold$totalRecords_CDR) == nrow(dt_cdr_silver),
          sum(dt_hour_gold$totalRecords_CDR)   == nrow(dt_cdr_silver),
          sum(dt_day_gold$totalRecords_CDR)    == nrow(dt_cdr_silver),
          sum(dt_status_type$records)          == nrow(dt_cdr_silver),
          sum(dt_pcmd_hour$procedures)         == nrow(dt_pcmd_silver),
          all(dt_hour_gold[, answered + dropped + missed == totalRecords_CDR]),
          all(dt_hour_gold[, call + text == totalRecords_CDR]))
cat("[CHECK] All gold grains reconcile to silver row counts\n")

cat("\n=========================================================\n")
cat(" Offline ETL Pipeline Completed Successfully\n")
cat("=========================================================\n")
