"""Generate the leadership report (PBIR) from the approved spec.

Reads the `Design Brief:` YAML in _brief/report-spec.md and writes a complete staged
report to _staging/Dashboard.Report (definition/ + StaticResources/), ready for
`powerbi-report-author validate` and installation into Dashboard.Report.

Run from the project root:  .venv/Scripts/python _staging/build_report.py
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "_brief" / "report-spec.md"
SRC_REPORT = ROOT / "Dashboard.Report"
OUT = ROOT / "_staging" / "Dashboard.Report"
CATALOG = ROOT / "_doc" / "_build" / "model_catalog.json"
BASE_THEME = Path.home() / ".claude/skills/powerbi-report-cli/references/design/assets/base.json"
THEME_NAME = "CorporateRed"

S_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.9.0/schema.json"
S_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
S_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"

RED, INK, DARK, MID, LIGHT, WHITE = "#E60000", "#25282B", "#4A4D4E", "#8C8F90", "#F2F2F2", "#FFFFFF"
TOWER_PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]  # validated; alphabetical tower order
BAND_H, MARGIN, GUTTER, W, H = 120, 32, 24, 1920, 1080
THEME_REV = 3  # bump when theme content changes so Desktop reloads it
SEVERITY_COLOURS = {"High": RED, "Medium": "#EDA100", "Low": "#8C8F90"}  # status colours, never tower hues
LONG_TEXT = {"Recommended Actions", "Evidence", "Hypothesis", "Definition", "Detectors", "Caveat"}

# ----------------------------------------------------------------------------------------
# Small builders
# ----------------------------------------------------------------------------------------


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def num(n):
    return lit(f"{n}D")


def integer(n):
    return lit(f"{n}L")


def text(s):
    return lit("'" + str(s).replace("'", "''") + "'")


def boolean(b):
    return lit("true" if b else "false")


def solid(hex_):
    return {"solid": {"color": lit(f"'{hex_}'")}}


def uid(*parts, n=20):
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:n]


def snap(v):
    return int(round(v / 8.0) * 8)


# ----------------------------------------------------------------------------------------
# Model field resolution
# ----------------------------------------------------------------------------------------
cat = json.loads(CATALOG.read_text(encoding="utf-8"))
COLUMNS = {(c["table"], c["name"]) for c in cat["columns"]} | {("Glossary", c) for c in ("Folder", "Measure", "Definition", "Format")}
MEASURES = {(m["table"], m["name"]) for m in cat["measures"]}
REF = re.compile(r"^([A-Za-z_][A-Za-z0-9_ ]*)\[(.+)\]$")


def parse(ref):
    m = REF.match(ref.strip())
    if not m:
        raise ValueError(f"bad field reference {ref}")
    t, n = m.group(1).strip(), m.group(2)
    if (t, n) in MEASURES:
        return t, n, "Measure"
    if (t, n) in COLUMNS:
        return t, n, "Column"
    raise KeyError(f"{ref} not in model")


def proj(ref):
    t, n, kind = parse(ref)
    return {"field": {kind: {"Expression": {"SourceRef": {"Entity": t}}, "Property": n}},
            "queryRef": f"{t}.{n}", "nativeQueryRef": n}


def avg_proj(ref):
    t, n, _ = parse(ref)
    col = {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": n}}
    return {"field": {"Aggregation": {"Expression": col, "Function": 1}},
            "queryRef": f"Avg({t}.{n})", "nativeQueryRef": f"Average of {n}"}


def field_expr(ref):
    t, n, kind = parse(ref)
    return {kind: {"Expression": {"SourceRef": {"Entity": t}}, "Property": n}}


def as_list(v):
    return v if isinstance(v, list) else [v]


# ----------------------------------------------------------------------------------------
# Geometry: 12 x 12 grid, fixed 120 px title band, 120 px KPI band, 9 equal content rows
# ----------------------------------------------------------------------------------------
COLW = (W - 2 * MARGIN - 11 * GUTTER) / 12
XL = {k: MARGIN + (k - 1) * (COLW + GUTTER) for k in range(1, 14)}
YL = {1: 0, 2: BAND_H + 16, 3: BAND_H + 16 + 72, 4: BAND_H + 16 + 120 + GUTTER}
ROWH = (H - MARGIN + GUTTER - YL[4]) / 9
for k in range(5, 14):
    YL[k] = YL[4] + (k - 4) * ROWH


def region_box(r):
    c1, r1, c2, r2 = r
    x, y = snap(XL[c1]), snap(YL[r1])
    right, bottom = snap(XL[c2] - GUTTER), snap(YL[r2] - GUTTER)
    return x, y, right - x, bottom - y


def slot_box(box, slot, of):
    x, y, w, h = box
    if w >= h:
        sw = (w - (of - 1) * 16) / of
        return snap(x + (slot - 1) * (sw + 16)), y, snap(sw), h
    sh = (h - (of - 1) * 16) / of
    return x, snap(y + (slot - 1) * (sh + 16)), w, snap(sh)


# ----------------------------------------------------------------------------------------
# Visual factories
# ----------------------------------------------------------------------------------------
COLOR = {}  # measure name -> hex, filled from color_map


def container(name, box, z, visual, howCreated=None):
    x, y, w, h = box
    out = {"$schema": S_VISUAL, "name": name,
           "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z}, "visual": visual}
    if howCreated:
        out["howCreated"] = howCreated
    return out


def vco(title=None, alt=None, background=True, border=True, padding=8):
    o = {"padding": [{"properties": {k: num(padding) for k in ("top", "bottom", "left", "right")}}]}
    if title is not None:
        o["title"] = [{"properties": {"show": boolean(True), "text": text(title), "fontSize": num(16),
                                      "fontColor": solid(INK), "bold": boolean(True)}}]
        o["subTitle"] = [{"properties": {"fontSize": num(13), "fontColor": solid(DARK)}}]
    else:
        o["title"] = [{"properties": {"show": boolean(False)}}]
    if alt:
        o["general"] = [{"properties": {"altText": text(alt[:250])}}]
    if not background:
        o["background"] = [{"properties": {"show": boolean(False)}}]
    if not border:
        o["border"] = [{"properties": {"show": boolean(False)}}]
    o["visualHeader"] = [{"properties": {"show": boolean(False)}}]
    return o


def band_shape():
    return container(uid("band"), (0, 0, W, BAND_H), 0, {
        "visualType": "shape",
        "objects": {
            "shape": [{"properties": {"tileShape": text("rectangle")}}],
            "fill": [{"properties": {"fillColor": solid(RED), "transparency": num(0)}, "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": boolean(False)}, "selector": {"id": "default"}}],
        },
        "visualContainerObjects": {"background": [{"properties": {"show": boolean(False)}}],
                                   "border": [{"properties": {"show": boolean(False)}}],
                                   "padding": [{"properties": {k: num(0) for k in ("top", "bottom", "left", "right")}}],
                                   "general": [{"properties": {"altText": text("Title band")}}]},
    })


def title_textbox(name, box, s):
    return container(name, box, 2000, {
        "visualType": "textbox",
        "objects": {"general": [{"properties": {"paragraphs": [{
            "textRuns": [{"value": s, "textStyle": {"fontFamily": "Segoe UI Semibold", "fontSize": "26px", "color": WHITE}}],
            "horizontalTextAlignment": "left"}]}}]},
        "visualContainerObjects": {"background": [{"properties": {"show": boolean(False)}}],
                                   "border": [{"properties": {"show": boolean(False)}}],
                                   "padding": [{"properties": {k: num(0) for k in ("top", "bottom", "left", "right")}}]},
    })


def subtitle_card(name, box):
    """Data Coverage Text on the red band (text measure in a borderless card)."""
    return container(name, box, 2100, {
        "visualType": "cardVisual",
        "query": {"queryState": {"Data": {"projections": [proj("_Measures[Data Coverage Text]")]}}},
        "objects": {
            "value": [{"properties": {"fontSize": num(13), "fontColor": solid(DARK), "bold": boolean(False),
                                      "horizontalAlignment": text("left")}, "selector": {"id": "default"}}],
            "label": [{"properties": {"show": boolean(False)}, "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": boolean(False)}, "selector": {"id": "default"}}],
            "padding": [{"properties": {"paddingUniform": num(0)}, "selector": {"id": "default"}}],
            "fillCustom": [{"properties": {"show": boolean(False)}, "selector": {"id": "default"}}],
        },
        "visualContainerObjects": vco(alt="Data coverage note", background=False, border=False, padding=0),
    })


def slicer(name, box, ref, mode, z):
    t, n, _ = parse(ref)
    header = {"Month": "Month", "Tower": "Tower", "Date": "Date range", "Risk Tier": "Risk tier", "Severity": "Severity",
              "Drop Rate Threshold": "Drop-rate threshold", "Capacity Multiplier": "Capacity multiplier", "Folder": "Folder"}.get(n, n)
    v = {"visualType": "slicer",
         "query": {"queryState": {"Values": {"projections": [proj(ref)]}}},
         "objects": {"data": [{"properties": {"mode": text("Between" if mode == "between" else "Dropdown")}}],
                     "header": [{"properties": {"show": boolean(True), "text": text(header), "fontColor": solid(INK)}}]},
         "visualContainerObjects": {
             "background": [{"properties": {"show": boolean(True), "color": solid(WHITE), "transparency": num(0)}}],
             "border": [{"properties": {"show": boolean(False)}}],
             "padding": [{"properties": {k: num(8) for k in ("top", "bottom", "left", "right")}}],
             "general": [{"properties": {"altText": text(f"{header} slicer")}}]}}
    if (t, n) in {("Date", "Month"), ("Tower", "Tower")}:
        v["syncGroup"] = {"groupName": f"{n}Sync", "fieldChanges": True, "filterChanges": True}
    return container(name, box, z, v)


def kpi_card(name, box, p, z):
    fb = p["field_bindings"]
    value = fb["value"]
    objects = {
        "value": [{"properties": {"fontSize": num(32), "fontColor": solid(INK)}, "selector": {"id": "default"}}],
        "label": [{"properties": {"show": boolean(True), "fontSize": num(14), "fontColor": solid(DARK)}, "selector": {"id": "default"}}],
        "padding": [{"properties": {"paddingUniform": num(8)}, "selector": {"id": "default"}}],
        "accentBar": [{"properties": {"show": boolean(True), "color": solid(COLOR.get(parse(value)[1], DARK))}, "selector": {"id": "default"}}],
    }
    # The reference measure (fb['reference']) is not drawn: the referenceLabel shape left cards blank in Desktop.
    return container(name, box, z, {
        "visualType": "cardVisual",
        "query": {"queryState": {"Data": {"projections": [proj(value)]}}},
        "objects": objects,
        "visualContainerObjects": vco(alt=p.get("purpose"), padding=4),
    })


def text_card(name, box, p, z):
    """Narrative / actions tile: multi-value card of text measures with wrapping."""
    return container(name, box, z, {
        "visualType": "cardVisual",
        "query": {"queryState": {"Data": {"projections": [proj(r) for r in as_list(p["field_bindings"])]}}},
        "objects": {
            "value": [{"properties": {"fontSize": num(13), "fontColor": solid(INK), "bold": boolean(False),
                                      "textWrap": boolean(True), "horizontalAlignment": text("left")}, "selector": {"id": "default"}}],
            "label": [{"properties": {"show": boolean(False)}, "selector": {"id": "default"}}],
            "accentBar": [{"properties": {"show": boolean(True), "color": solid(RED)}, "selector": {"id": "default"}}],
            # Thin inner padding so a two-line sentence fits under the 16pt visual title
            "padding": [{"properties": {"paddingUniform": num(6)}, "selector": {"id": "default"}}],
            "layout": [{"properties": {"paddingUniform": num(0)}, "selector": {"id": "default"}}],
        },
        "visualContainerObjects": vco(title=title_for(p), alt=p.get("purpose"), padding=4),
    })


def title_for(p):
    return p.get("purpose", "").replace(" (fixed evaluation, not filtered by slicers)", "")


def sort_def(p, category_ref, measure_ref):
    sp = p.get("sort_policy")
    if sp in ("value_desc", "value_asc") and measure_ref:
        return {"sort": [{"field": field_expr(measure_ref), "direction": "Descending" if sp == "value_desc" else "Ascending"}],
                "isDefaultSort": False}
    if sp in ("natural_order", "category_asc") and category_ref:
        return {"sort": [{"field": field_expr(category_ref), "direction": "Ascending"}], "isDefaultSort": False}
    return None


def cartesian(name, box, p, z):
    kind = p["kind"]
    fb = p["field_bindings"]
    ys = as_list(fb["Y"])
    qs = {"Category": {"projections": [proj(fb["Category"])]}, "Y": {"projections": [proj(y) for y in ys]}}
    if fb.get("Series"):
        qs["Series"] = {"projections": [proj(fb["Series"])]}
    query = {"queryState": qs}
    sd = sort_def(p, fb["Category"], ys[0])
    if sd and kind != "lineChart":
        query["sortDefinition"] = sd
    objects = {"legend": [{"properties": {"show": boolean(len(ys) > 1 or bool(fb.get("Series"))), "position": text("Top")}}]}
    if fb.get("Series") and parse(fb["Series"])[1] == "Severity":
        st, sn, _ = parse(fb["Series"])
        objects["dataPoint"] = [{"properties": {"fill": solid(c)}, "selector": {"data": [{"scopeId": {"Comparison": {
            "ComparisonKind": 0, "Left": {"Column": {"Expression": {"SourceRef": {"Entity": st}}, "Property": sn}},
            "Right": {"Literal": {"Value": f"'{v}'"}}}}}]}} for v, c in SEVERITY_COLOURS.items()]
    if not fb.get("Series"):
        if len(ys) == 1:
            colour = COLOR.get(parse(ys[0])[1], DARK)
            objects["dataPoint"] = [{"properties": {"defaultColor": solid(colour)}}]
        else:
            objects["dataPoint"] = [{"properties": {"fill": solid(COLOR.get(parse(y)[1], DARK))},
                                     "selector": {"metadata": proj(y)["queryRef"]}} for y in ys]
    if kind in ("barChart", "columnChart", "clusteredBarChart"):
        objects["labels"] = [{"properties": {"show": boolean(True)}}]
    objects["general"] = [{"properties": {"responsive": boolean(False)}}]
    objects["categoryAxis"] = [{"properties": {"fontSize": num(13)}}]
    objects["valueAxis"] = [{"properties": {"fontSize": num(12)}}]
    objects["legend"][0]["properties"]["fontSize"] = num(13)
    if "labels" in objects:
        objects["labels"][0]["properties"]["fontSize"] = num(12)
    if kind == "lineChart":
        objects["labels"] = [{"properties": {"show": boolean(False)}}]
        objects["lineStyles"] = [{"properties": {"areaShow": boolean(False)}}]
    return container(name, box, z, {"visualType": kind, "query": query, "objects": objects,
                                    "visualContainerObjects": vco(title=title_for(p), alt=p.get("purpose"))})


def scatter(name, box, p, z):
    fb = p["field_bindings"]
    qs = {"Category": {"projections": [proj(fb["Details"])]}, "X": {"projections": [proj(fb["X"])]},
          "Y": {"projections": [proj(fb["Y"])]}}
    if fb.get("Size"):
        qs["Size"] = {"projections": [proj(fb["Size"])]}
    return container(name, box, z, {"visualType": "scatterChart", "query": {"queryState": qs},
                                    "objects": {"categoryLabels": [{"properties": {"show": boolean(True), "fontSize": num(12)}}],
                                                "categoryAxis": [{"properties": {"fontSize": num(12)}}],
                                                "valueAxis": [{"properties": {"fontSize": num(12)}}],
                                                "general": [{"properties": {"responsive": boolean(False)}}]},
                                    "visualContainerObjects": vco(title=title_for(p), alt=p.get("purpose"))})


def azure_map(name, box, p, z):
    fb = p["field_bindings"]
    qs = {"Category": {"projections": [proj(fb["Tooltip"])]}, "Y": {"projections": [avg_proj(fb["Latitude"])]},
          "X": {"projections": [avg_proj(fb["Longitude"])]}, "Size": {"projections": [proj(fb["Size"])]},
          "Tooltips": {"projections": [proj(fb["Color"])]}}
    return container(name, box, z, {"visualType": "azureMap", "query": {"queryState": qs},
                                    "visualContainerObjects": vco(title=title_for(p), alt=p.get("purpose"))})


def table_visual(name, box, p, z):
    """Flat table (tableEx) for every list; measures go in Values beside the columns.

    Lists with a long text column use fixed widths so the text wraps instead of
    scrolling sideways; zero-value rows are filtered out when the list is an alert log."""
    refs = as_list(p["field_bindings"])
    cols = [r for r in refs if parse(r)[2] == "Column"]
    meas = [r for r in refs if parse(r)[2] == "Measure"]
    objects = {"total": [{"properties": {"totals": boolean(False)}}],
               "values": [{"properties": {"wordWrap": boolean(True)}}]}
    names = [parse(r)[1] for r in refs]
    long_cols = [r for r in refs if parse(r)[1] in LONG_TEXT]
    usable = box[2] - 40
    est = {r: max(150 if parse(r)[2] == "Column" else 80, int(8.8 * len(parse(r)[1]) + 32)) for r in refs if r not in long_cols}
    for r in est:
        if parse(r)[1] in ("Measure", "Detector", "Model"):
            est[r] = 210
    if long_cols:
        rest = max(180, (usable - sum(est.values())) / len(long_cols))
        widths = {**est, **{r: rest for r in long_cols}}
    else:
        widths = est
    fixed = {r: w for r, w in widths.items() if parse(r)[2] == "Column" and r not in long_cols}
    flex = {r: w for r, w in widths.items() if r not in fixed}
    room = usable - sum(fixed.values())
    scale = room / sum(flex.values()) if flex else 1
    widths = {**fixed, **{r: max(84, w * scale) for r, w in flex.items()}}
    objects["columnHeaders"] = [{"properties": {"autoSizeColumnWidth": boolean(False), "columnAdjustment": text("fixedWidth"),
                                                "wordWrap": boolean(True)}}]
    objects["columnWidth"] = [{"properties": {"value": num(int(w))}, "selector": {"metadata": proj(r)["queryRef"]}}
                              for r, w in widths.items()]
    visual = {"visualType": "tableEx",
              "query": {"queryState": {"Values": {"projections": [proj(r) for r in refs]}}},
              "objects": objects}
    sd = sort_def(p, cols[0] if cols else None, meas[0] if meas else None)
    if sd:
        visual["query"]["sortDefinition"] = sd
    visual["visualContainerObjects"] = vco(title=title_for(p), alt=p.get("purpose"))
    out = container(name, box, z, visual)
    if "Anomaly Hours" in names and len(cols) > 1:
        out["filterConfig"] = {"filters": [measure_gt_zero(name, "_Measures", "Anomaly Hours")]}
    return out


def measure_gt_zero(vname, table, measure):
    return {"name": uid("flt", vname, measure), "type": "Advanced",
            "field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": measure}},
            "filter": {"Version": 2, "From": [{"Name": "m", "Entity": table, "Type": 0}],
                       "Where": [{"Condition": {"Comparison": {"ComparisonKind": 1,
                                                               "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": measure}},
                                                               "Right": {"Literal": {"Value": "0D"}}}}}]}}


def heatmap(name, box, p, z):
    fb = p["field_bindings"]
    visual = {"visualType": "pivotTable",
              "query": {"queryState": {"Rows": {"projections": [proj(fb["Rows"])]},
                                       "Columns": {"projections": [proj(fb["Columns"])]},
                                       "Values": {"projections": [proj(fb["Values"])]}}},
              "objects": {"subTotals": [{"properties": {"rowSubtotals": boolean(False), "columnSubtotals": boolean(False)}}],
                          "columnHeaders": [{"properties": {"autoSizeColumnWidth": boolean(False), "columnAdjustment": text("fixedWidth"),
                                                            "fontSize": num(10)}}],
                          "rowHeaders": [{"properties": {"fontSize": num(11)}}],
                          "columnWidth": [{"properties": {"value": num(int((box[2] - 40 - 112) / 24))},
                                           "selector": {"metadata": proj(fb["Values"])["queryRef"]}},
                                          {"properties": {"value": num(112)}, "selector": {"metadata": proj(fb["Rows"])["queryRef"]}}],
                          "columnFormatting": [{"properties": {"labelPrecision": integer(1), "labelDisplayUnits": num(1000)},
                                                "selector": {"metadata": proj(fb["Values"])["queryRef"]}}],
                          "values": [{"properties": {"fontSize": num(10)}},
                                     {"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
                              "Input": field_expr(fb["Values"]),
                              "FillRule": {"linearGradient2": {"min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}}, "max": {"color": {"Literal": {"Value": f"'{RED}'"}}},
                                                               "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}},
                                      "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": proj(fb["Values"])["queryRef"]}}]},
              "visualContainerObjects": vco(title=title_for(p), alt=p.get("purpose"))}
    return container(name, box, z, visual)


def back_button(name, box):
    return container(name, box, 2200, {
        "visualType": "actionButton",
        "objects": {
            "text": [{"properties": {"show": boolean(True)}},
                     {"properties": {"text": text("Back"), "fontSize": num(14), "fontColor": solid(RED),
                                     "horizontalAlignment": text("center")}, "selector": {"id": "default"}}],
            "icon": [{"properties": {"show": boolean(False)}}],
            "fill": [{"properties": {"show": boolean(True)}},
                     {"properties": {"fillColor": solid(WHITE)}, "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": boolean(False)}}],
            "shape": [{"properties": {"tileShape": text("rectangleRounded")}, "selector": {"id": "default"}}],
        },
        "visualContainerObjects": {"background": [{"properties": {"show": boolean(False)}}],
                                   "border": [{"properties": {"show": boolean(False)}}],
                                   "visualLink": [{"properties": {"show": boolean(True), "type": text("Back")}}],
                                   "general": [{"properties": {"altText": text("Back to the previous page")}}]},
        "drillFilterOtherVisuals": True,
    }, howCreated="InsertVisualButton")


# ----------------------------------------------------------------------------------------
# Build
# ----------------------------------------------------------------------------------------


def build():
    spec = SPEC.read_text(encoding="utf-8")
    brief = yaml.safe_load(re.search(r"```yaml\n(.*?)```", spec, re.S).group(1))["Design Brief"]
    for c in brief["color_map"]:
        COLOR[parse(c["measure"])[1]] = c["color"]

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SRC_REPORT, OUT, ignore=shutil.ignore_patterns("pages", ".pbi", "RegisteredResources"))
    # Staged binding points two levels up so validation can resolve the model
    pbir = json.loads((OUT / "definition.pbir").read_text(encoding="utf-8"))
    pbir["datasetReference"]["byPath"]["path"] = "../../Dashboard.SemanticModel"
    (OUT / "definition.pbir").write_text(json.dumps(pbir, indent=2), encoding="utf-8")

    # Theme
    theme = json.loads(BASE_THEME.read_text(encoding="utf-8"))
    theme_file = f"{THEME_NAME}-{uid('theme', json.dumps(brief, sort_keys=True), THEME_REV, n=8)}.json"
    theme.update({"name": theme_file, "dataColors": TOWER_PALETTE + [RED, DARK],
                  "good": "#008300", "neutral": "#EDA100", "bad": RED,
                  "maximum": RED, "center": "#F6B3B3", "minimum": WHITE, "foreground": INK, "background": WHITE,
                  "tableAccent": RED})
    for k, size in {"callout": 32, "title": 16, "header": 14, "label": 13}.items():
        theme["textClasses"].setdefault(k, {})["fontSize"] = size

    def lift(node):
        """Raise every chart/slicer font in the theme to a readable minimum (12-13pt)."""
        if isinstance(node, dict):
            for key, val in node.items():
                if key in ("fontSize", "textSize", "titleFontSize") and isinstance(val, (int, float)):
                    node[key] = max(val + 3, 12)
                else:
                    lift(val)
        elif isinstance(node, list):
            for v in node:
                lift(v)
    lift(theme["visualStyles"])
    lc = theme["visualStyles"].get("lineChart", {}).get("*", {})
    for st in lc.get("lineStyles", []):
        st["areaShow"] = False
    for lb in lc.get("labels", []):
        lb["show"] = False
    # Drop base-theme card properties this schema does not recognise
    card_style = theme["visualStyles"].get("cardVisual", {}).get("*", {})
    for bad in ("border", "spacing", "padding"):
        card_style.pop(bad, None)
    for k in theme["textClasses"]:
        theme["textClasses"][k]["fontFace"] = "Segoe UI Semibold" if k in ("callout", "header") else "Segoe UI"
        theme["textClasses"][k]["color"] = INK
    reg = OUT / "StaticResources" / "RegisteredResources"
    reg.mkdir(parents=True, exist_ok=True)
    (reg / theme_file).write_text(json.dumps(theme, indent=2), encoding="utf-8")

    report = json.loads((OUT / "definition" / "report.json").read_text(encoding="utf-8"))
    base = report["themeCollection"]["baseTheme"]
    report["themeCollection"]["customTheme"] = {"name": theme_file, "reportVersionAtImport": base["reportVersionAtImport"],
                                                "type": "RegisteredResources"}
    pkgs = [p for p in report.get("resourcePackages", []) if p.get("name") != "RegisteredResources"]
    pkgs.append({"name": "RegisteredResources", "type": "RegisteredResources",
                 "items": [{"name": theme_file, "path": theme_file, "type": "CustomTheme"}]})
    report["resourcePackages"] = pkgs
    (OUT / "definition" / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    pages_dir = OUT / "definition" / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    order, counts = [], {}
    for page in brief["pages"]:
        pid = uid("page", page["name"])
        order.append(pid)
        pdir = pages_dir / pid
        (pdir / "visuals").mkdir(parents=True)
        lc = page["layout_contract"]
        regions = lc["grid"]["regions"]
        page_json = {"$schema": S_PAGE, "name": pid, "displayName": page["name"], "displayOption": "FitToPage",
                     "height": H, "width": W,
                     "objects": {"background": [{"properties": {"color": solid(LIGHT), "transparency": num(0)}}]}}
        if page.get("role") == "drillthrough":
            fname = "Filter" + uid("dt", pid, n=24)
            col = {"Column": {"Expression": {"SourceRef": {"Entity": "Tower"}}, "Property": "Tower"}}
            page_json["filterConfig"] = {"filters": [{"name": fname, "field": col, "type": "Categorical", "howCreated": "Drillthrough"}]}
            page_json["pageBinding"] = {"name": "Pod", "type": "Drillthrough",
                                        "parameters": [{"name": "Param_" + fname, "boundFilter": fname, "fieldExpr": col}]}
            page_json["visibility"] = "HiddenInViewMode"
        (pdir / "page.json").write_text(json.dumps(page_json, indent=2), encoding="utf-8")

        visuals = [band_shape()]
        header = regions["header"]
        hx = MARGIN
        hw = snap(XL[header[2]] - GUTTER) - hx if header[2] <= 12 else W - 2 * MARGIN
        z = 3000
        for p in lc["placements"]:
            vid = uid(pid, p["id"])
            kind = p["kind"]
            if p["id"] == "page_title":
                visuals.append(title_textbox(vid, (hx, 16, hw, 48), p["text"]))
                visuals.append(subtitle_card(uid(pid, "coverage"), (hx, 70, hw, 36)))
                continue
            z += 100
            if p["region"] in ("filters", "nav"):
                r = regions[p["region"]]
                fx, fw = snap(XL[r[0]]), snap(XL[r[2]] - GUTTER) - snap(XL[r[0]])
                of = p.get("of", 1)
                sw = (fw - (of - 1) * 16) / of
                x = snap(fx + (p.get("slot", 1) - 1) * (sw + 16))
                if kind == "slicer":
                    h = 104 if p.get("slicer_type") == "between" else 80
                    visuals.append(slicer(vid, (x, 8, snap(sw), h), p["field_bindings"], p.get("slicer_type"), z))
                else:
                    visuals.append(back_button(vid, (fx + fw - 160, 36, 160, 48)))
                continue
            box = region_box(regions[p["region"]])
            if p.get("of"):
                box = slot_box(box, p["slot"], p["of"])
            if kind == "cardVisual" and isinstance(p["field_bindings"], dict):
                visuals.append(kpi_card(vid, box, p, z))
            elif kind in ("multiRowCard", "cardVisual"):
                visuals.append(text_card(vid, box, p, z))
            elif kind in ("lineChart", "columnChart", "barChart", "clusteredBarChart"):
                visuals.append(cartesian(vid, box, p, z))
            elif kind == "scatterChart":
                visuals.append(scatter(vid, box, p, z))
            elif kind == "azureMap":
                visuals.append(azure_map(vid, box, p, z))
            elif kind == "pivotTable":
                visuals.append(heatmap(vid, box, p, z))
            elif kind == "tableEx":
                visuals.append(table_visual(vid, box, p, z))
            else:
                raise ValueError(f"unsupported kind {kind}")
        for v in visuals:
            vdir = pdir / "visuals" / v["name"]
            vdir.mkdir()
            (vdir / "visual.json").write_text(json.dumps(v, indent=2), encoding="utf-8")
        counts[page["name"]] = len(visuals)

    (pages_dir / "pages.json").write_text(json.dumps({"$schema": S_PAGES, "pageOrder": order, "activePageName": order[0]},
                                                     indent=2), encoding="utf-8")
    print(f"theme {theme_file}")
    for k, v in counts.items():
        print(f"{k:<30} {v} visuals")
    print(f"total {sum(counts.values())} visuals on {len(counts)} pages -> {OUT}")


if __name__ == "__main__":
    build()
