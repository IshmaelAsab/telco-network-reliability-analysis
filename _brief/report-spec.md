# Report Spec — Network Reliability Leadership Report

## Report identity
- Report name: Network Reliability Analytics (Dashboard.pbip)
- Semantic model: Dashboard.SemanticModel (local PBIP; 21 tables, 146 measures, validated in Phases 2 and 4)
- Audience: Executives / board and network-operations leadership
- Primary purpose: Track reliability, see why it moves (load, towers, signalling), anticipate demand and capacity, and act on alerts and the tower playbook
- Delivery target: Local PBIP only (publishing not in scope)

## Semantic model binding
- Entry mode: Local Model
- Model name: Dashboard
- connectionString: byPath `../Dashboard.SemanticModel` (existing `definition.pbir`, unchanged)

## User decisions and constraints
- Scope: 10 pages approved in Phase 0 (decision Q7); the Statistical Insights page moved here from Phase 4
- Page count: 10 (9 report pages + 1 drill-through page counted within the 10; the existing blank "Page 1" is removed)
- Interactivity: native Power BI page tabs for navigation (no custom navigator); Tower Detail is a drill-through page on `Tower[Tower]` with a Back button; Month and Tower slicers synced across pages where present; visual interactions left at default cross-filter
- Design direction: brand-red corporate theme without brand name or logos (Phase 0 brief)
- Publishing: none
- Tooling: `powerbi-report-author` CLI for validation and Desktop preview; Node or Python generator `_staging/build_report.py`
- Model edit permissions: one approved addition — a `Glossary` calculated table built from the model's own measure metadata (below)
- Accessibility: WCAG AA text contrast, alt text on every chart, legends for 2+ series with direct labels on up to 4, no colour-only encoding of status
- Data caveats: simulated data; every page footer area carries the `Data Coverage Text` measure ("Data: … | 6 towers | simulated data") inside the page title band subtitle

## Narrative
- Core story: Reliability is driven first by load and second by two structurally weak towers (Oakland, Los Angeles); signalling latency is an early warning; demand is predictable with ETS; the new consensus detector catches real incidents with far fewer false alarms.
- Audience promise: In under a minute a leader can see whether the network is healthy, which towers need action, and what is coming next week.
- Key questions answered: Is reliability on track? Where and why is it worse? When is demand highest and is capacity enough? What is out of pattern now? What does the evidence say we should do?

## Design identity
- Tone: Corporate Executive — brand red on white, restrained greys, generous whitespace, numbers first
- Signature: a solid brand-red title band on every page carrying an insight headline (white text) and the data-coverage note, above a 6-tile KPI strip with comparison context

## Page plan
1. **Executive Overview** — Executive Summary, variant A (trend + ranking + detail). KPI strip, daily drop-rate trend with 7-day rolling line, narrative tile (dynamic headline + anomaly status), drop rate by tower, tower scorecard table with risk tier and actions.
2. **Reliability & Call Quality** — Analytical Canvas, variant B (control chart hero). KPI strip, Laney-style p-chart (drop rate with centre line and control limits), drop rate by hour (load effect), call vs text failure by tower, tower confidence-interval table. Slicers: Month, Tower, Drop Rate Threshold.
3. **Traffic & Time Intelligence** — Analytical Canvas, variant A (heatmap hero). Weekday × hour heatmap, daily records vs same day last week, hour-of-day index, weekend vs weekday by tower, weekly table. Slicers: Date range, Tower.
4. **Towers & Geography** — Comparative Benchmark, variant A. Azure Map bubbles (size = records, colour = drop rate), traffic share, volume vs drop-rate scatter, ranked tower table. Slicers: Month, Risk Tier.
5. **Forecast & Capacity** — Analytical Canvas, variant A. Actual + ETS forecast with calibrated band, capacity utilisation by tower, model benchmark table, maintenance windows. Slicers: Tower, Capacity Multiplier.
6. **Anomaly Detection & Alerts** — Operational Monitor, variant A. Anomaly timeline by severity, detector precision comparison, consensus anomaly log. Slicers: Month, Tower, Severity.
7. **Signalling (PCMD)** — Analytical Canvas, variant C (trend band). Procedure duration trend by tower, duration by procedure, slow-procedure rate by hour, tower signalling table. Slicers: Month, Tower.
8. **Statistical Insights** — Narrative Story, variant A. Verdict counts, hypothesis verdict table, model benchmark chart, detector scorecard table. No slicers (results are fixed outputs).
9. **Tower Detail** (drill-through) — Analytical Canvas, variant B. Tower KPIs, recommended actions, drop-rate trend vs network, demand vs forecast, tower anomaly log. Back button.
10. **Glossary** — reference page. Searchable table of every visible measure with its folder and definition, sourced from the model metadata. Slicer: Folder.

## Design system summary
- Theme: `CorporateRed.json` adapted from the skill base theme; brand red `#E60000`, ink `#25282B`, dark grey `#4A4D4E`, mid grey `#8C8F90`, light grey `#F2F2F2` page background, white visual containers.
- Colour semantics: red = drop rate, alerts and the focus series; dark grey = traffic volume and context; blue `#2a78d6` = ETS forecast (band tint `#C9DCF5`); severity High `#E60000` / Medium `#F08A8A`; towers use the validated colour-blind-safe categorical order (LA blue, SF orange, SD aqua, SJ yellow, Oakland magenta, Sacramento green) whenever tower is a legend.
- Typography: Segoe UI Semibold for titles and KPI values, Segoe UI for body; title band 22 pt white; KPI values 26 pt; visual titles 12 pt.
- Layout: 1920 × 1080, 12 × 12 grid, 32 px margin, 24 px gutter, 8 px snap; title band = row 1; KPI strip = rows 2–3.
- Accessibility: AA contrast (white on `#E60000` = 4.6:1); alt text on every data visual; tab order follows reading order; status never colour-only (tier and severity are text columns).

## Model requirements
- Existing measures: all 146 measures (folders 00–10, 99) — no changes
- New table (approval requested with this spec): `Glossary` = `SELECTCOLUMNS ( FILTER ( INFO.VIEW.MEASURES (), [Table] = "_Measures" && NOT [IsHidden] ), "Folder", [DisplayFolder], "Measure", [Name], "Definition", [Description], "Format", [FormatString] )` — a calculated table, no relationships; refreshed with the model so definitions never drift from the measures
- New calculated columns: none
- Relationship/sort requirements: none (all sort-by columns exist)

## Canonical design contract

```yaml
Design Brief:
  generated_by: powerbi-report-cli
  contract_version: 1
  mode: greenfield
  design_identity:
    tone: "Corporate Executive: brand red on white, restrained greys, numbers first, generous whitespace"
    signature: "Solid brand-red title band with a white insight headline and data-coverage note on every page, above a 6-tile KPI strip with comparison context"
  archetype: Executive Summary
  navigation_model: none
  color_map:
    - measure: _Measures[Drop Rate]
      color: "#E60000"
      tint: "#FDE0E0"
    - measure: _Measures[Drop Rate Rolling 7D]
      color: "#8C8F90"
      tint: "#ECECEC"
    - measure: _Measures[Total Records]
      color: "#4A4D4E"
      tint: "#E6E6E6"
    - measure: _Measures[Records Same Day LW]
      color: "#BEBEBE"
      tint: "#F2F2F2"
    - measure: _Measures[ETS Forecast Records]
      color: "#2a78d6"
      tint: "#C9DCF5"
    - measure: _Measures[ETS Lower Bound]
      color: "#9FC1EC"
      tint: "#E3EEFB"
    - measure: _Measures[ETS Upper Bound]
      color: "#9FC1EC"
      tint: "#E3EEFB"
    - measure: _Measures[Anomaly Hours]
      color: "#E60000"
      tint: "#FDE0E0"
    - measure: _Measures[Capacity Utilisation %]
      color: "#4A4D4E"
      tint: "#E6E6E6"
    - measure: _Measures[Avg Procedure Duration (ms)]
      color: "#4A4D4E"
      tint: "#E6E6E6"
    - measure: _Measures[Call Drop Rate]
      color: "#E60000"
      tint: "#FDE0E0"
    - measure: _Measures[Text Failure Rate]
      color: "#8C8F90"
      tint: "#ECECEC"
  pages:
    - name: Executive Overview
      role: landing
      archetype: Executive
      layout_variant: A
      variant_rationale: "Daily trend and tower ranking are the two questions leaders ask first; the scorecard table carries the actions."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Red title band with Month and Tower slicers; KPI strip; drop-rate trend left; narrative tile and tower ranking right; scorecard table across the bottom."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:    [1, 1, 8, 2]
            filters:   [8, 1, 13, 2]
            kpis:      [1, 2, 13, 4]
            trend:     [1, 4, 8, 9]
            narrative: [8, 4, 13, 6]
            towers:    [8, 6, 13, 9]
            detail:    [1, 9, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Drop rate 3.7%: load and two weak towers drive most failures"
            purpose: "State the network headline before any chart; subtitle line shows Data Coverage Text."
          - id: month_slicer
            region: filters
            kind: slicer
            field_bindings: "Date[Month]"
            slicer_type: dropdown
            slot: 1
            of: 2
          - id: tower_slicer
            region: filters
            kind: slicer
            field_bindings: "Tower[Tower]"
            slicer_type: dropdown
            slot: 2
            of: 2
          - id: kpi_records
            region: kpis
            kind: cardVisual
            purpose: "How much traffic, and how does it compare with last week?"
            field_bindings: { value: "_Measures[Total Records]", reference: "_Measures[Records WoW %]" }
            color_strategy: measure_match
            slot: 1
            of: 6
          - id: kpi_drop
            region: kpis
            kind: cardVisual
            purpose: "Is the drop rate improving?"
            field_bindings: { value: "_Measures[Drop Rate]", reference: "_Measures[Drop Rate WoW (bps)]" }
            color_strategy: measure_match
            slot: 2
            of: 6
          - id: kpi_answer
            region: kpis
            kind: cardVisual
            purpose: "What share of events succeed?"
            field_bindings: { value: "_Measures[Answer Rate]", reference: "_Measures[Miss Rate]" }
            color_strategy: none
            slot: 3
            of: 6
          - id: kpi_anomalies
            region: kpis
            kind: cardVisual
            purpose: "How many tower-hours raised a consensus alert?"
            field_bindings: { value: "_Measures[Anomaly Hours]", reference: "_Measures[High-Severity Anomalies]" }
            color_strategy: measure_match
            slot: 4
            of: 6
          - id: kpi_forecast
            region: kpis
            kind: cardVisual
            purpose: "What demand is expected next week?"
            field_bindings: { value: "_Measures[Forecast Next 7D]", reference: "_Measures[Capacity Utilisation %]" }
            color_strategy: measure_match
            slot: 5
            of: 6
          - id: kpi_risk
            region: kpis
            kind: cardVisual
            purpose: "How many towers are high risk?"
            field_bindings: { value: "_Measures[High-Risk Towers]", reference: "_Measures[Medium-Risk Towers]" }
            color_strategy: semantic
            slot: 6
            of: 6
          - id: drop_trend
            region: trend
            kind: lineChart
            purpose: "How is the daily drop rate moving against its 7-day trend?"
            field_bindings: { Category: "Date[Date]", Y: ["_Measures[Drop Rate]", "_Measures[Drop Rate Rolling 7D]"] }
            color_strategy: measure_match
          - id: narrative_tile
            region: narrative
            kind: multiRowCard
            purpose: "What changed and what is out of pattern, in words?"
            field_bindings: ["_Measures[Headline Reliability Text]", "_Measures[Anomaly Status Text]"]
            insight_basis: "Dynamic narrative measures: worst tower and week-over-week change (single day), consensus anomaly counts by severity."
            color_strategy: none
          - id: tower_ranking
            region: towers
            kind: barChart
            purpose: "Which towers drop the most calls?"
            field_bindings: { Category: "Tower[Tower]", Y: "_Measures[Drop Rate]" }
            sort_policy: value_desc
            color_strategy: measure_match
          - id: scorecard_table
            region: detail
            kind: tableEx
            purpose: "Which towers need action, and what action?"
            field_bindings: ["Tower[Tower]", "_Measures[Tower Risk Score]", "_Measures[Tower Risk Tier]", "_Measures[Drop Rate]", "_Measures[Drop Rate vs Network (bps)]", "_Measures[Anomaly Hours]", "_Measures[Capacity Utilisation %]", "_Measures[Recommended Actions]"]
            sort_policy: value_desc
            color_strategy: semantic
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: detail, pct_of_content: 36 }
          balance_rationale: "KPI strip, trend, narrative plus ranking, and the action table each answer a distinct leadership question; the action table is largest because it carries the decisions."
    - name: Reliability & Call Quality
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "The control chart is the page's evidence that a change is real, so it takes the hero slot beside the load effect."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Three slicers inline; KPI strip; p-chart hero left, drop rate by hour right; call vs text by tower and the confidence-interval table below."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:   [1, 1, 7, 2]
            filters:  [7, 1, 13, 2]
            kpis:     [1, 2, 13, 4]
            pchart:   [1, 4, 8, 9]
            hourly:   [8, 4, 13, 9]
            outcomes: [1, 9, 6, 13]
            ci:       [6, 9, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Peak hours drop 2x off-peak (5.4% vs 2.6%); Oakland and LA worst"
            purpose: "Headline the reliability story."
          - id: month_slicer
            region: filters
            kind: slicer
            field_bindings: "Date[Month]"
            slicer_type: dropdown
            slot: 1
            of: 3
          - id: tower_slicer
            region: filters
            kind: slicer
            field_bindings: "Tower[Tower]"
            slicer_type: dropdown
            slot: 2
            of: 3
          - id: threshold_slicer
            region: filters
            kind: slicer
            field_bindings: "Drop Rate Threshold[Drop Rate Threshold]"
            slicer_type: dropdown
            slot: 3
            of: 3
          - id: kpi_drop
            region: kpis
            kind: cardVisual
            purpose: "Overall drop rate with its 95% interval."
            field_bindings: { value: "_Measures[Drop Rate]", reference: "_Measures[Drop Rate CI Upper]" }
            color_strategy: measure_match
            slot: 1
            of: 6
          - id: kpi_call_drop
            region: kpis
            kind: cardVisual
            purpose: "How often are voice calls dropped?"
            field_bindings: { value: "_Measures[Call Drop Rate]", reference: "_Measures[Text Failure Rate]" }
            color_strategy: measure_match
            slot: 2
            of: 6
          - id: kpi_miss
            region: kpis
            kind: cardVisual
            purpose: "How often are events missed?"
            field_bindings: { value: "_Measures[Miss Rate]", reference: "_Measures[Failure Rate]" }
            color_strategy: none
            slot: 3
            of: 6
          - id: kpi_dropped_duration
            region: kpis
            kind: cardVisual
            purpose: "How long do dropped calls last compared with answered calls?"
            field_bindings: { value: "_Measures[Avg Dropped Call Duration (s)]", reference: "_Measures[Avg Answered Call Duration (s)]" }
            color_strategy: none
            slot: 4
            of: 6
          - id: kpi_breach_towers
            region: kpis
            kind: cardVisual
            purpose: "How many towers exceed the alert threshold?"
            field_bindings: { value: "_Measures[Towers Above Threshold]", reference: "_Measures[Drop Rate Threshold Value]" }
            color_strategy: semantic
            slot: 5
            of: 6
          - id: kpi_breach_hours
            region: kpis
            kind: cardVisual
            purpose: "How many tower-hours exceed the threshold?"
            field_bindings: { value: "_Measures[Tower-Hours Above Threshold]", reference: "_Measures[Hours in Selection]" }
            color_strategy: semantic
            slot: 6
            of: 6
          - id: p_chart
            region: pchart
            kind: lineChart
            purpose: "Is any day's drop rate outside normal variation?"
            field_bindings: { Category: "Date[Date]", Y: ["_Measures[Drop Rate]", "_Measures[p-Chart Centre Line]", "_Measures[p-Chart UCL]", "_Measures[p-Chart LCL]"] }
            color_strategy: measure_match
            insight_basis: "Control limits from the selection's centre line; points above UCL are special-cause days."
          - id: drop_by_hour
            region: hourly
            kind: columnChart
            purpose: "Does the drop rate rise in busy hours?"
            field_bindings: { Category: "Time[Hour]", Y: "_Measures[Drop Rate]" }
            sort_policy: natural_order
            color_strategy: measure_match
          - id: call_vs_text
            region: outcomes
            kind: clusteredBarChart
            purpose: "Do calls fail more than texts at each tower?"
            field_bindings: { Category: "Tower[Tower]", Y: ["_Measures[Call Drop Rate]", "_Measures[Text Failure Rate]"] }
            sort_policy: value_desc
            color_strategy: measure_match
          - id: ci_table
            region: ci
            kind: tableEx
            purpose: "Which tower differences are statistically real?"
            field_bindings: ["Tower[Tower]", "_Measures[Drop Rate]", "_Measures[Drop Rate CI Lower]", "_Measures[Drop Rate CI Upper]", "_Measures[Drop Rate vs Network (bps)]", "_Measures[Drop Rate Z-Score]", "_Measures[Out of Control Flag]"]
            sort_policy: value_desc
            color_strategy: semantic
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: pchart, pct_of_content: 27 }
          balance_rationale: "Control chart and load effect share the upper band; the comparison chart and evidence table share the lower band; no region exceeds 27%."
    - name: Traffic & Time Intelligence
      role: detail
      archetype: Analytical
      layout_variant: A
      variant_rationale: "Demand is two-dimensional (weekday x hour), so the heatmap is the hero; time-intelligence comparisons sit beside it."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Date range and Tower slicers; KPI strip of time-intelligence measures; heatmap hero left; daily vs last week and hour index right; weekend effect and weekly table below."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:  [1, 1, 8, 2]
            filters: [8, 1, 13, 2]
            kpis:    [1, 2, 13, 4]
            heatmap: [1, 4, 8, 10]
            daily:   [8, 4, 13, 7]
            index:   [8, 7, 13, 10]
            weekend: [1, 10, 7, 13]
            weekly:  [7, 10, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Evening peak at 18:00 carries 2.2x an average hour; demand grows week on week"
            purpose: "Headline the demand pattern."
          - id: date_range_slicer
            region: filters
            kind: slicer
            field_bindings: "Date[Date]"
            slicer_type: between
            insight_basis: "This page compares arbitrary date ranges (weeks, incident windows), not just months."
            slot: 1
            of: 2
          - id: tower_slicer
            region: filters
            kind: slicer
            field_bindings: "Tower[Tower]"
            slicer_type: dropdown
            slot: 2
            of: 2
          - id: kpi_records
            region: kpis
            kind: cardVisual
            purpose: "Total traffic in the selection."
            field_bindings: { value: "_Measures[Total Records]", reference: "_Measures[Avg Records per Day]" }
            color_strategy: measure_match
            slot: 1
            of: 6
          - id: kpi_wow
            region: kpis
            kind: cardVisual
            purpose: "Week-over-week change."
            field_bindings: { value: "_Measures[Records WoW %]", reference: "_Measures[Records Same Day LW]" }
            color_strategy: semantic
            slot: 2
            of: 6
          - id: kpi_mom
            region: kpis
            kind: cardVisual
            purpose: "Month-over-month change, like-for-like days."
            field_bindings: { value: "_Measures[Records MoM %]", reference: "_Measures[Records Same Period LM]" }
            color_strategy: semantic
            slot: 3
            of: 6
          - id: kpi_rolling
            region: kpis
            kind: cardVisual
            purpose: "Traffic in the last 7 days of the selection."
            field_bindings: { value: "_Measures[Records Rolling 7D]", reference: "_Measures[Records WTD]" }
            color_strategy: none
            slot: 4
            of: 6
          - id: kpi_busy_hour
            region: kpis
            kind: cardVisual
            purpose: "When is the busiest hour and how peaky is demand?"
            field_bindings: { value: "_Measures[Busy Hour]", reference: "_Measures[Busy Hour Ratio]" }
            color_strategy: none
            slot: 5
            of: 6
          - id: kpi_peak_share
            region: kpis
            kind: cardVisual
            purpose: "Share of traffic in the 17:00-21:59 peak."
            field_bindings: { value: "_Measures[Peak Period Share]", reference: "_Measures[Weekend vs Weekday Volume %]" }
            color_strategy: none
            slot: 6
            of: 6
          - id: weekday_hour_heatmap
            region: heatmap
            kind: pivotTable
            purpose: "Which weekday-hour combinations are busiest?"
            field_bindings: { Rows: "Date[Day Name]", Columns: "Time[Hour]", Values: "_Measures[Avg Records per Hour]" }
            color_strategy: gradient
          - id: daily_vs_lw
            region: daily
            kind: lineChart
            purpose: "How does each day compare with the same day last week?"
            field_bindings: { Category: "Date[Date]", Y: ["_Measures[Total Records]", "_Measures[Records Same Day LW]"] }
            color_strategy: measure_match
          - id: hour_index
            region: index
            kind: columnChart
            purpose: "How much busier is each hour than an average hour?"
            field_bindings: { Category: "Time[Hour]", Y: "_Measures[Hour of Day Index]" }
            sort_policy: natural_order
            color_strategy: gradient
          - id: weekend_effect
            region: weekend
            kind: barChart
            purpose: "Which towers get busier or quieter at weekends?"
            field_bindings: { Category: "Tower[Tower]", Y: "_Measures[Weekend vs Weekday Volume %]" }
            sort_policy: value_desc
            color_strategy: semantic
          - id: weekly_table
            region: weekly
            kind: tableEx
            purpose: "Week-by-week volume and reliability."
            field_bindings: ["Date[Week]", "_Measures[Total Records]", "_Measures[Avg Records per Day]", "_Measures[Drop Rate]", "_Measures[Drop Rate Rolling 7D]"]
            sort_policy: natural_order
            color_strategy: none
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: heatmap, pct_of_content: 32 }
          balance_rationale: "The heatmap needs width for 24 hour columns; the two right-hand charts and the two lower visuals keep at least 15 cells each."
    - name: Towers & Geography
      role: detail
      archetype: Comparative
      layout_variant: A
      variant_rationale: "Six towers across California: the map shows where, the share and scatter show size versus reliability, the table ranks them."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Month and Risk Tier slicers; KPI strip; map left; traffic share and volume-vs-drop scatter right; ranked table across the bottom."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:  [1, 1, 8, 2]
            filters: [8, 1, 13, 2]
            kpis:    [1, 2, 13, 4]
            map:     [1, 4, 7, 10]
            share:   [7, 4, 13, 7]
            scatter: [7, 7, 13, 10]
            ranking: [1, 10, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "At the same load, Oakland and Los Angeles have ~1.9x San Diego's odds of a drop"
            purpose: "Headline the tower comparison."
          - id: month_slicer
            region: filters
            kind: slicer
            field_bindings: "Date[Month]"
            slicer_type: dropdown
            slot: 1
            of: 2
          - id: tier_slicer
            region: filters
            kind: slicer
            field_bindings: "Tower Scorecard[Risk Tier]"
            slicer_type: dropdown
            slot: 2
            of: 2
          - id: kpi_towers
            region: kpis
            kind: cardVisual
            purpose: "How many towers carry traffic?"
            field_bindings: { value: "_Measures[Active Towers]", reference: "_Measures[Traffic Concentration (HHI)]" }
            color_strategy: none
            slot: 1
            of: 6
          - id: kpi_worst
            region: kpis
            kind: cardVisual
            purpose: "Which tower is worst?"
            field_bindings: { value: "_Measures[Worst Tower]", reference: "_Measures[Worst Tower Drop Rate]" }
            color_strategy: semantic
            slot: 2
            of: 6
          - id: kpi_network
            region: kpis
            kind: cardVisual
            purpose: "What is the network benchmark?"
            field_bindings: { value: "_Measures[Network Drop Rate]", reference: "_Measures[Drop Rate]" }
            color_strategy: measure_match
            slot: 3
            of: 6
          - id: kpi_gap
            region: kpis
            kind: cardVisual
            purpose: "How far is the selection from load-adjusted expectation?"
            field_bindings: { value: "_Measures[Load-Adjusted Reliability Gap]", reference: "_Measures[Recent Drop Trend (pp)]" }
            color_strategy: semantic
            slot: 4
            of: 6
          - id: kpi_high_risk
            region: kpis
            kind: cardVisual
            purpose: "How many high-risk towers?"
            field_bindings: { value: "_Measures[High-Risk Towers]", reference: "_Measures[Medium-Risk Towers]" }
            color_strategy: semantic
            slot: 5
            of: 6
          - id: kpi_risk_score
            region: kpis
            kind: cardVisual
            purpose: "Average risk score of the selection."
            field_bindings: { value: "_Measures[Tower Risk Score]", reference: "_Measures[Tower Risk Tier]" }
            color_strategy: semantic
            slot: 6
            of: 6
          - id: tower_map
            region: map
            kind: azureMap
            purpose: "Where are the towers, how busy are they and how reliable?"
            field_bindings: { Latitude: "Tower[Latitude]", Longitude: "Tower[Longitude]", Size: "_Measures[Total Records]", Color: "_Measures[Drop Rate]", Tooltip: "Tower[Tower]" }
            color_strategy: gradient
          - id: traffic_share
            region: share
            kind: barChart
            purpose: "Which towers carry the most traffic?"
            field_bindings: { Category: "Tower[Tower]", Y: "_Measures[Tower Traffic Share]" }
            sort_policy: value_desc
            color_strategy: measure_match
          - id: volume_vs_drop
            region: scatter
            kind: scatterChart
            purpose: "Are busier towers less reliable?"
            field_bindings: { Details: "Tower[Tower]", X: "_Measures[Avg Records per Hour]", Y: "_Measures[Drop Rate]", Size: "_Measures[Total Records]" }
            color_strategy: unique
          - id: ranking_table
            region: ranking
            kind: tableEx
            purpose: "How do towers rank on volume, reliability and risk?"
            field_bindings: ["Tower[Tower]", "_Measures[Total Records]", "_Measures[Tower Traffic Share]", "_Measures[Drop Rate]", "_Measures[Tower Drop Rate Rank]", "_Measures[Load-Adjusted Reliability Gap]", "_Measures[Tower Risk Score]", "_Measures[Tower Risk Tier]"]
            sort_policy: value_desc
            color_strategy: semantic
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: map, pct_of_content: 27 }
          balance_rationale: "Map and two comparison charts share the analysis band equally by area; the ranking table spans the width for eight columns."
    - name: Forecast & Capacity
      role: detail
      archetype: Analytical
      layout_variant: A
      variant_rationale: "The forecast with its band is the planning evidence; capacity, model accuracy and maintenance windows support it."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Tower and Capacity Multiplier slicers; KPI strip; actual + ETS forecast hero; utilisation by tower; model benchmark and maintenance tables below."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:   [1, 1, 8, 2]
            filters:  [8, 1, 13, 2]
            kpis:     [1, 2, 13, 4]
            forecast: [1, 4, 9, 9]
            util:     [9, 4, 13, 9]
            models:   [1, 9, 7, 13]
            maint:    [7, 9, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Next week's busy hour reaches ~90% of assumed capacity at every tower"
            purpose: "Headline the capacity outlook."
          - id: tower_slicer
            region: filters
            kind: slicer
            field_bindings: "Tower[Tower]"
            slicer_type: dropdown
            slot: 1
            of: 2
          - id: multiplier_slicer
            region: filters
            kind: slicer
            field_bindings: "Capacity Multiplier[Capacity Multiplier]"
            slicer_type: dropdown
            slot: 2
            of: 2
          - id: kpi_next7d
            region: kpis
            kind: cardVisual
            purpose: "Expected traffic next week."
            field_bindings: { value: "_Measures[Forecast Next 7D]", reference: "_Measures[Prophet Next 7D (Reference)]" }
            color_strategy: measure_match
            slot: 1
            of: 6
          - id: kpi_busy_load
            region: kpis
            kind: cardVisual
            purpose: "Highest expected hourly load (upper bound)."
            field_bindings: { value: "_Measures[Forecast Busy Hour Load]", reference: "_Measures[Busy Hour Records]" }
            color_strategy: none
            slot: 2
            of: 6
          - id: kpi_capacity
            region: kpis
            kind: cardVisual
            purpose: "Assumed hourly capacity."
            field_bindings: { value: "_Measures[Capacity per Hour]", reference: "_Measures[Capacity Multiplier Value]" }
            color_strategy: none
            slot: 3
            of: 6
          - id: kpi_util
            region: kpis
            kind: cardVisual
            purpose: "How close is the busy hour to capacity?"
            field_bindings: { value: "_Measures[Capacity Utilisation %]", reference: "_Measures[Capacity Headroom %]" }
            color_strategy: measure_match
            slot: 4
            of: 6
          - id: kpi_watch
            region: kpis
            kind: cardVisual
            purpose: "How many towers are on capacity watch?"
            field_bindings: { value: "_Measures[Towers on Capacity Watch]", reference: "_Measures[Active Towers]" }
            color_strategy: semantic
            slot: 5
            of: 6
          - id: kpi_accuracy
            region: kpis
            kind: cardVisual
            purpose: "How accurate is the forecasting model out of sample?"
            field_bindings: { value: "_Measures[Best Model WAPE]", reference: "_Measures[Best Forecast Model]" }
            color_strategy: none
            slot: 6
            of: 6
          - id: forecast_chart
            region: forecast
            kind: lineChart
            purpose: "What happened and what is expected over the next 7 days, with uncertainty?"
            field_bindings: { Category: "Date[Date]", Y: ["_Measures[Total Records]", "_Measures[ETS Forecast Records]", "_Measures[ETS Lower Bound]", "_Measures[ETS Upper Bound]"] }
            color_strategy: measure_match
          - id: util_by_tower
            region: util
            kind: barChart
            purpose: "Which towers are closest to capacity?"
            field_bindings: { Category: "Tower[Tower]", Y: "_Measures[Capacity Utilisation %]" }
            sort_policy: value_desc
            color_strategy: measure_match
            insight_basis: "Reference line at the 90% watch level."
          - id: model_table
            region: models
            kind: tableEx
            purpose: "Why ETS? Out-of-sample accuracy by model."
            field_bindings: ["Forecast Model Summary[Model]", "_Measures[Model WAPE]", "_Measures[Model Peak Coverage]", "Forecast Model Summary[Chosen]"]
            sort_policy: natural_order
            color_strategy: none
          - id: maintenance_table
            region: maint
            kind: tableEx
            purpose: "When is the lowest-impact maintenance window per tower?"
            field_bindings: ["Tower[Tower]", "Maintenance Windows[Window Rank]", "Maintenance Windows[Window Start]", "Maintenance Windows[Window End]", "_Measures[Capacity Utilisation %]"]
            sort_policy: natural_order
            color_strategy: none
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: forecast, pct_of_content: 30 }
          balance_rationale: "The forecast hero needs width for 63 days; utilisation and the two tables each keep at least 20 cells."
    - name: Anomaly Detection & Alerts
      role: detail
      archetype: Operational
      layout_variant: A
      variant_rationale: "Operators need when, how good the alerting is, and the actionable list; the log is the largest region."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Month, Tower and Severity slicers; KPI strip; anomaly timeline by severity; detector precision comparison; consensus anomaly log."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:    [1, 1, 7, 2]
            filters:   [7, 1, 13, 2]
            kpis:      [1, 2, 13, 4]
            timeline:  [1, 4, 8, 8]
            detectors: [8, 4, 13, 8]
            log:       [1, 8, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Consensus alerts caught all 4 incidents at 41% precision (legacy: 5%)"
            purpose: "Headline alert quality."
          - id: month_slicer
            region: filters
            kind: slicer
            field_bindings: "Date[Month]"
            slicer_type: dropdown
            slot: 1
            of: 3
          - id: tower_slicer
            region: filters
            kind: slicer
            field_bindings: "Tower[Tower]"
            slicer_type: dropdown
            slot: 2
            of: 3
          - id: severity_slicer
            region: filters
            kind: slicer
            field_bindings: "Anomaly Log[Severity]"
            slicer_type: dropdown
            slot: 3
            of: 3
          - id: kpi_anomalies
            region: kpis
            kind: cardVisual
            purpose: "How many tower-hours raised a consensus alert?"
            field_bindings: { value: "_Measures[Anomaly Hours]", reference: "_Measures[Anomaly Rate %]" }
            color_strategy: measure_match
            slot: 1
            of: 6
          - id: kpi_high
            region: kpis
            kind: cardVisual
            purpose: "How many are high severity?"
            field_bindings: { value: "_Measures[High-Severity Anomalies]", reference: "_Measures[Medium-Severity Anomalies]" }
            color_strategy: semantic
            slot: 2
            of: 6
          - id: kpi_volume
            region: kpis
            kind: cardVisual
            purpose: "Volume alerts (outages, flash crowds)."
            field_bindings: { value: "_Measures[Volume Anomalies]", reference: "_Measures[Towers with Anomalies]" }
            color_strategy: none
            slot: 3
            of: 6
          - id: kpi_reliability
            region: kpis
            kind: cardVisual
            purpose: "Reliability alerts (drop-rate spikes and drifts)."
            field_bindings: { value: "_Measures[Reliability Anomalies]", reference: "_Measures[Last Anomaly Time]" }
            color_strategy: none
            slot: 4
            of: 6
          - id: kpi_signalling
            region: kpis
            kind: cardVisual
            purpose: "Signalling-latency alerts."
            field_bindings: { value: "_Measures[Signalling Anomalies]", reference: "_Measures[Detector Flags (Any)]" }
            color_strategy: none
            slot: 5
            of: 6
          - id: kpi_precision
            region: kpis
            kind: cardVisual
            purpose: "What share of alerts were real incidents?"
            field_bindings: { value: "_Measures[Anomaly Precision %]", reference: "_Measures[Legacy Detector Precision]" }
            color_strategy: semantic
            slot: 6
            of: 6
          - id: anomaly_timeline
            region: timeline
            kind: columnChart
            purpose: "When did alerts occur, and how severe were they?"
            field_bindings: { Category: "Date[Date]", Series: "Anomaly Log[Severity]", Y: "_Measures[Anomaly Hours]" }
            sort_policy: natural_order
            color_strategy: semantic
          - id: detector_precision
            region: detectors
            kind: barChart
            purpose: "Which detectors are trustworthy? (fixed evaluation, not filtered by slicers)"
            field_bindings: { Category: "Detector Scorecard[Detector]", Y: "_Measures[Detector Precision]" }
            sort_policy: value_desc
            color_strategy: semantic
          - id: anomaly_log
            region: log
            kind: tableEx
            purpose: "Which tower-hours need investigation, and which detectors fired?"
            field_bindings: ["Date[Date]", "Time[Hour Label]", "Tower[Tower]", "Anomaly Log[Severity]", "Anomaly Log[Detectors]", "Anomaly Log[Ground Truth Incident]", "_Measures[Anomaly Hours]"]
            sort_policy: natural_order
            color_strategy: semantic
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: log, pct_of_content: 45 }
          balance_rationale: "Operational Monitor: the actionable log is the hero by design; the timeline and precision chart keep 28 and 20 cells, enough to read."
    - name: Signalling (PCMD)
      role: detail
      archetype: Analytical
      layout_variant: C
      variant_rationale: "The San Jose slowdown is a time event, so a full-width trend band leads; breakdowns sit below."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Month and Tower slicers; KPI strip; full-width duration trend by tower; duration by procedure, slow rate by hour and tower table below."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:    [1, 1, 8, 2]
            filters:   [8, 1, 13, 2]
            kpis:      [1, 2, 13, 4]
            trend:     [1, 4, 13, 8]
            procedure: [1, 8, 5, 13]
            hourly:    [5, 8, 9, 13]
            towers:    [9, 8, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Each +100 ms of signalling time raises drop odds 1.5x; San Jose spiked to 588 ms"
            purpose: "Headline the signalling finding."
          - id: month_slicer
            region: filters
            kind: slicer
            field_bindings: "Date[Month]"
            slicer_type: dropdown
            slot: 1
            of: 2
          - id: tower_slicer
            region: filters
            kind: slicer
            field_bindings: "Tower[Tower]"
            slicer_type: dropdown
            slot: 2
            of: 2
          - id: kpi_procedures
            region: kpis
            kind: cardVisual
            purpose: "Control-plane volume."
            field_bindings: { value: "_Measures[PCMD Procedures]", reference: "_Measures[Slow Procedures]" }
            color_strategy: none
            slot: 1
            of: 6
          - id: kpi_avg_ms
            region: kpis
            kind: cardVisual
            purpose: "Average procedure time."
            field_bindings: { value: "_Measures[Avg Procedure Duration (ms)]", reference: "_Measures[Avg Hourly P95 Duration (ms)]" }
            color_strategy: measure_match
            slot: 2
            of: 6
          - id: kpi_p95
            region: kpis
            kind: cardVisual
            purpose: "Tail latency."
            field_bindings: { value: "_Measures[Avg Hourly P95 Duration (ms)]", reference: "_Measures[Peak Hourly P95 Duration (ms)]" }
            color_strategy: none
            slot: 3
            of: 6
          - id: kpi_slow
            region: kpis
            kind: cardVisual
            purpose: "Share of procedures over 500 ms."
            field_bindings: { value: "_Measures[Slow Procedure Rate]", reference: "_Measures[Slow Procedures]" }
            color_strategy: semantic
            slot: 4
            of: 6
          - id: kpi_sig_alerts
            region: kpis
            kind: cardVisual
            purpose: "Signalling alerts raised."
            field_bindings: { value: "_Measures[Signalling Anomalies]", reference: "_Measures[Anomaly Hours]" }
            color_strategy: none
            slot: 5
            of: 6
          - id: kpi_drop_link
            region: kpis
            kind: cardVisual
            purpose: "Drop rate alongside signalling for the selection."
            field_bindings: { value: "_Measures[Drop Rate]", reference: "_Measures[Network Drop Rate]" }
            color_strategy: measure_match
            slot: 6
            of: 6
          - id: duration_trend
            region: trend
            kind: lineChart
            purpose: "When and where did signalling slow down?"
            field_bindings: { Category: "Date[Date]", Series: "Tower[Tower]", Y: "_Measures[Avg Procedure Duration (ms)]" }
            color_strategy: unique
          - id: duration_by_procedure
            region: procedure
            kind: barChart
            purpose: "Which procedures are slowest?"
            field_bindings: { Category: "Signalling Hourly[Procedure]", Y: "_Measures[Avg Procedure Duration (ms)]" }
            sort_policy: value_desc
            color_strategy: measure_match
          - id: slow_by_hour
            region: hourly
            kind: columnChart
            purpose: "Do slow procedures rise in busy hours?"
            field_bindings: { Category: "Time[Hour]", Y: "_Measures[Slow Procedure Rate]" }
            sort_policy: natural_order
            color_strategy: gradient
          - id: tower_signalling_table
            region: towers
            kind: tableEx
            purpose: "Signalling and reliability side by side per tower."
            field_bindings: ["Tower[Tower]", "_Measures[Avg Procedure Duration (ms)]", "_Measures[Slow Procedure Rate]", "_Measures[Drop Rate]"]
            sort_policy: value_desc
            color_strategy: semantic
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: trend, pct_of_content: 36 }
          balance_rationale: "The incident is a time event so the trend spans the width; the three lower visuals split the remaining band evenly."
    - name: Statistical Insights
      role: detail
      archetype: Narrative
      layout_variant: A
      variant_rationale: "A results page: verdict counts, the verdict table as evidence, then the two model-selection comparisons."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Full-width title band (no slicers: fixed results); verdict KPI strip; hypothesis verdict table; model benchmark chart and detector scorecard table."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:    [1, 1, 13, 2]
            kpis:      [1, 2, 13, 4]
            verdicts:  [1, 4, 13, 9]
            models:    [1, 9, 7, 13]
            detectors: [7, 9, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "5 of 8 hypotheses supported; ETS beats Prophet and the consensus detector beats the legacy rule"
            purpose: "Headline the evidence."
          - id: kpi_supported
            region: kpis
            kind: cardVisual
            purpose: "Hypotheses supported."
            field_bindings: { value: "_Measures[Hypotheses Supported]", reference: "_Measures[Hypotheses Partly Supported]" }
            color_strategy: semantic
            slot: 1
            of: 6
          - id: kpi_partly
            region: kpis
            kind: cardVisual
            purpose: "Hypotheses partly supported."
            field_bindings: { value: "_Measures[Hypotheses Partly Supported]", reference: "_Measures[Hypotheses Supported]" }
            color_strategy: semantic
            slot: 2
            of: 6
          - id: kpi_rejected
            region: kpis
            kind: cardVisual
            purpose: "Hypotheses rejected."
            field_bindings: { value: "_Measures[Hypotheses Rejected]", reference: "_Measures[Hypotheses Supported]" }
            color_strategy: semantic
            slot: 3
            of: 6
          - id: kpi_best_model
            region: kpis
            kind: cardVisual
            purpose: "Which forecasting model won?"
            field_bindings: { value: "_Measures[Best Forecast Model]", reference: "_Measures[Best Model WAPE]" }
            color_strategy: none
            slot: 4
            of: 6
          - id: kpi_consensus_precision
            region: kpis
            kind: cardVisual
            purpose: "Consensus alert precision."
            field_bindings: { value: "_Measures[Consensus Detector Precision]", reference: "_Measures[Legacy Detector Precision]" }
            color_strategy: semantic
            slot: 5
            of: 6
          - id: kpi_legacy_precision
            region: kpis
            kind: cardVisual
            purpose: "Legacy alert precision for comparison."
            field_bindings: { value: "_Measures[Legacy Detector Precision]", reference: "_Measures[Consensus Detector Precision]" }
            color_strategy: semantic
            slot: 6
            of: 6
          - id: verdict_table
            region: verdicts
            kind: tableEx
            purpose: "What did each hypothesis test find?"
            field_bindings: ["Hypothesis Verdicts[Hypothesis ID]", "Hypothesis Verdicts[Hypothesis]", "Hypothesis Verdicts[Verdict]", "Hypothesis Verdicts[Evidence]"]
            sort_policy: natural_order
            color_strategy: semantic
          - id: model_wape
            region: models
            kind: barChart
            purpose: "Which forecasting model is most accurate out of sample?"
            field_bindings: { Category: "Forecast Model Summary[Model]", Y: "_Measures[Model WAPE]" }
            sort_policy: value_asc
            color_strategy: semantic
          - id: detector_table
            region: detectors
            kind: tableEx
            purpose: "How did each detector score against the incident log?"
            field_bindings: ["Detector Scorecard[Detector]", "_Measures[Detector Precision]", "_Measures[Detector False Flags per Week]", "Detector Scorecard[INC-01 Signalling Slowdown]", "Detector Scorecard[INC-02 Site Outage]", "Detector Scorecard[INC-03 Gradual Degradation]", "Detector Scorecard[INC-04 Flash Crowd]"]
            sort_policy: natural_order
            color_strategy: semantic
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: verdicts, pct_of_content: 45 }
          balance_rationale: "The verdict table carries long evidence text and needs width and height; the two comparisons keep 24 cells each."
    - name: Tower Detail
      role: drillthrough
      archetype: Analytical
      layout_variant: B
      variant_rationale: "One tower's story: status, actions, reliability trend, demand outlook and its alerts."
      navigation:
        - element: button
          action: Back
          label: "Back"
      page_background: "#F2F2F2"
      layout_summary: "Title band with Back button; tower KPI strip; recommended actions tile; drop-rate trend vs network; demand vs forecast; tower anomaly log. Drill-through field Tower[Tower]."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:    [1, 1, 10, 2]
            nav:       [10, 1, 13, 2]
            kpis:      [1, 2, 13, 4]
            actions:   [1, 4, 5, 9]
            trend:     [5, 4, 13, 9]
            forecast:  [1, 9, 7, 13]
            anomalies: [7, 9, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Tower deep dive: reliability, demand, alerts and the actions to take"
            purpose: "Frame the drill-through page; the selected tower shows in the KPI strip."
          - id: back_button
            region: nav
            kind: actionButton
            purpose: "Return to the page the user drilled from."
          - id: kpi_risk
            region: kpis
            kind: cardVisual
            purpose: "Tower risk score and tier."
            field_bindings: { value: "_Measures[Tower Risk Score]", reference: "_Measures[Tower Risk Tier]" }
            color_strategy: semantic
            slot: 1
            of: 6
          - id: kpi_drop
            region: kpis
            kind: cardVisual
            purpose: "Tower drop rate vs network."
            field_bindings: { value: "_Measures[Drop Rate]", reference: "_Measures[Drop Rate vs Network (bps)]" }
            color_strategy: measure_match
            slot: 2
            of: 6
          - id: kpi_gap
            region: kpis
            kind: cardVisual
            purpose: "Structural gap after load adjustment."
            field_bindings: { value: "_Measures[Load-Adjusted Reliability Gap]", reference: "_Measures[Recent Drop Trend (pp)]" }
            color_strategy: semantic
            slot: 3
            of: 6
          - id: kpi_alerts
            region: kpis
            kind: cardVisual
            purpose: "Consensus alerts at this tower."
            field_bindings: { value: "_Measures[Anomaly Hours]", reference: "_Measures[High-Severity Anomalies]" }
            color_strategy: measure_match
            slot: 4
            of: 6
          - id: kpi_capacity
            region: kpis
            kind: cardVisual
            purpose: "Capacity status next week."
            field_bindings: { value: "_Measures[Capacity Status]", reference: "_Measures[Capacity Utilisation %]" }
            color_strategy: semantic
            slot: 5
            of: 6
          - id: kpi_maintenance
            region: kpis
            kind: cardVisual
            purpose: "Best maintenance window next week."
            field_bindings: { value: "_Measures[Next Maintenance Window]", reference: "_Measures[Forecast Next 7D]" }
            color_strategy: none
            slot: 6
            of: 6
          - id: actions_tile
            region: actions
            kind: multiRowCard
            purpose: "What should we do at this tower?"
            field_bindings: ["_Measures[Recommended Actions]", "_Measures[Headline Reliability Text]"]
            insight_basis: "Playbook actions triggered by the tower's reliability gap, trend, capacity and alert load (notebook 08)."
            color_strategy: none
          - id: drop_vs_network
            region: trend
            kind: lineChart
            purpose: "Is this tower's drop rate drifting away from the network?"
            field_bindings: { Category: "Date[Date]", Y: ["_Measures[Drop Rate]", "_Measures[Drop Rate Rolling 7D]", "_Measures[Network Drop Rate]"] }
            color_strategy: measure_match
          - id: demand_forecast
            region: forecast
            kind: lineChart
            purpose: "How does demand compare with next week's forecast?"
            field_bindings: { Category: "Date[Date]", Y: ["_Measures[Total Records]", "_Measures[ETS Forecast Records]", "_Measures[ETS Upper Bound]"] }
            color_strategy: measure_match
          - id: tower_anomalies
            region: anomalies
            kind: tableEx
            purpose: "Which hours at this tower raised alerts?"
            field_bindings: ["Date[Date]", "Time[Hour Label]", "Anomaly Log[Severity]", "Anomaly Log[Detectors]", "Anomaly Log[Ground Truth Incident]", "_Measures[Anomaly Hours]"]
            sort_policy: natural_order
            color_strategy: semantic
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: trend, pct_of_content: 30 }
          balance_rationale: "Trend is the main evidence; the actions tile is a text composite (actions plus headline) and the two lower visuals keep 24 cells each."
    - name: Glossary
      role: detail
      archetype: Narrative
      layout_variant: A
      variant_rationale: "Reference page: one searchable definitions table generated from the model metadata."
      navigation: []
      page_background: "#F2F2F2"
      layout_summary: "Title band with a Folder slicer; one full-width definitions table."
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions:
            header:   [1, 1, 9, 2]
            filters:  [9, 1, 13, 2]
            glossary: [1, 2, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Every KPI on this report, defined from the model itself"
            purpose: "Explain the page and its source."
          - id: folder_slicer
            region: filters
            kind: slicer
            field_bindings: "Glossary[Folder]"
            slicer_type: dropdown
          - id: glossary_table
            region: glossary
            kind: tableEx
            purpose: "What does each measure mean and how is it formatted?"
            field_bindings: ["Glossary[Folder]", "Glossary[Measure]", "Glossary[Definition]", "Glossary[Format]"]
            sort_policy: category_asc
            color_strategy: none
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region: { name: glossary, pct_of_content: 100 }
          balance_rationale: "Single-purpose reference page: the definitions table is the only content and needs full width for long definitions."
  interaction_pattern:
    drill_targets: [Tower Detail]
    cross_filter_rules: "Default Filter between data visuals on each page; slicers filter all visuals; Detector Scorecard, Forecast Model Summary and Hypothesis Verdicts visuals are unrelated utility tables and are not filtered by date or tower slicers (stated in their visual titles)."
  accessibility:
    alt_text_strategy: "headline+trend for line charts; comparison framing for bars; chart+structure for tables and maps"
    contrast_notes: "White title text on #E60000 is 4.6:1 (AA for 22 pt); light-red tints only as backgrounds behind dark text; severity and tier always shown as text, colour is secondary."
  theme:
    base: "references/design/assets/base.json adapted as CorporateRed.json"
    user_overrides: "Brand red #E60000 as the only saturated accent; no brand name or logo."
```

## Implementation notes
- Model changes: add the `Glossary` calculated table (approved with this spec), refresh with `Calculate`, save, verify TMDL.
- PBIR/report authoring: `_staging/build_report.py` generates every page and visual from this YAML plus `CorporateRed.json`; output staged under `_staging/report/`, validated, then copied into `Dashboard.Report/definition` with Desktop closed. Existing blank "Page 1" removed.
- Validation: `powerbi-report-author` schema validation on every generated file; JSON parse check; page and visual counts.
- Desktop screenshot verification: reopen `Dashboard.pbip`, capture all 10 pages, fix visual, binding and layout issues, re-validate.
- Backup: `_backup/report_before_phase5/definition` before any copy-in.
- Publishing boundary: none.
- Risks: Azure Map may be disabled by tenant/admin settings — fallback is a filled bubble map off and a ranked bar chart in the same region; long evidence text in the verdict table needs word wrap; drill-through requires the Tower[Tower] field on source visuals (present on pages 1, 2, 4, 7).
