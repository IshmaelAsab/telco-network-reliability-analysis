"""Crop every report visual from the full-page Desktop screenshots.

The red title band marks the canvas (1920 x 1080 page units), so its pixel bounds give the
scale and offset. Each visual's position comes from its visual.json, so crops always match
the installed report. Writes ds_images/visuals/<page>/<n>_<name>.png and visuals.json.
Usage (from the project root): .venv/Scripts/python _doc/_build/crop_visuals.py
"""
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PAGES = ROOT / "Dashboard.Report" / "definition" / "pages"
SHOTS = HERE / "ds_images" / "pages"
OUT = HERE / "ds_images" / "visuals"
OUT.mkdir(parents=True, exist_ok=True)


def lit(v):
    try:
        return v["expr"]["Literal"]["Value"].strip("'")
    except (KeyError, TypeError):
        return None


def canvas_box(img):
    a = np.asarray(img.convert("RGB")).astype(int)
    red = (a[..., 0] > 200) & (a[..., 1] < 40) & (a[..., 2] < 40)
    ys, xs = np.where(red)
    top = ys.min()
    row = red[top + 5]
    left, right = np.where(row)[0].min(), np.where(row)[0].max()
    scale = (right - left + 1) / 1920
    return left, top, scale


index = []
for pdir in sorted(PAGES.iterdir()):
    if not (pdir / "page.json").exists():
        continue
    name = json.loads((pdir / "page.json").read_text(encoding="utf-8"))["displayName"]
    shot = SHOTS / f"{name}.png"
    if not shot.exists():
        continue
    img = Image.open(shot)
    x0, y0, s = canvas_box(img)
    safe = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
    (OUT / safe).mkdir(exist_ok=True)
    kpis = []
    for vj in (pdir / "visuals").glob("*/visual.json"):
        v = json.loads(vj.read_text(encoding="utf-8"))
        vt = v["visual"]["visualType"]
        pos = v["position"]
        if vt in ("shape", "textbox", "slicer", "actionButton"):
            continue
        if vt == "cardVisual" and pos["y"] < 120:  # data-coverage line in the band
            continue
        title = lit((v["visual"].get("visualContainerObjects", {}).get("title") or [{}])[0].get("properties", {}).get("text"))
        fields = [p.get("nativeQueryRef") for st in v["visual"].get("query", {}).get("queryState", {}).values()
                  for p in st.get("projections", [])]
        rec = {"page": name, "id": v["name"], "type": vt, "title": title, "fields": fields,
               "x": pos["x"], "y": pos["y"], "w": pos["width"], "h": pos["height"]}
        if vt == "cardVisual" and not title and pos["height"] <= 140:
            kpis.append(rec)
            continue
        index.append(rec)
    if kpis:  # one image for the whole KPI strip
        xs = min(k["x"] for k in kpis); xe = max(k["x"] + k["w"] for k in kpis)
        ys = min(k["y"] for k in kpis); ye = max(k["y"] + k["h"] for k in kpis)
        index.append({"page": name, "id": "kpi_strip", "type": "kpiStrip", "title": "KPI strip",
                      "fields": [f for k in sorted(kpis, key=lambda k: k["x"]) for f in k["fields"]],
                      "x": xs, "y": ys, "w": xe - xs, "h": ye - ys})
    band = {"page": name, "id": "title_band", "type": "band", "title": "Title band", "fields": [], "x": 0, "y": 0, "w": 1920, "h": 120}
    index.append(band)
    for rec in [r for r in index if r["page"] == name]:
        pad = 4
        box = (int(x0 + (rec["x"] - pad) * s), int(y0 + (rec["y"] - pad) * s),
               int(x0 + (rec["x"] + rec["w"] + pad) * s), int(y0 + (rec["y"] + rec["h"] + pad) * s))
        f = OUT / safe / f"{int(rec['y']):04d}_{int(rec['x']):04d}_{rec['id']}.png"
        img.crop(box).save(f)
        rec["file"] = str(f.relative_to(HERE)).replace("\\", "/")
(HERE / "ds_images" / "visuals.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
print(len(index), "crops")

