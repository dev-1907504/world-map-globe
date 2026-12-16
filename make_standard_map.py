#!/usr/bin/env python3
"""Switch administrative-map country data to the Chinese standard world map
(GS(2016)1666, vectorised from the public dataset 0x3st/standard_world_map).

Outputs:
  assets/admin-base-4k.webp     political fills (China includes Taiwan; Spratly painted as China)
  assets/admin-landmask-8k.png  land mask
  assets/standard-outlines.json country outlines (coast + national borders)
  assets/nine-dash.json        nine-dash line (GS(2019)1822 / STATAGIS)
  data-src/standard_china_wgs84.json  China polygon for clipping/filtering
"""
import json, math, hashlib
from pathlib import Path
import numpy as np
import shapefile
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, MultiPolygon, LineString

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data-src"
A = ROOT / "assets"
OCEAN = (211, 231, 247)
PALETTE = [
    (250, 228, 188), (204, 234, 202), (248, 211, 206), (204, 223, 248),
    (238, 230, 181), (225, 211, 244), (213, 236, 201), (246, 218, 186),
]
R = 6378137.0
COS30 = math.cos(math.radians(30.0))
LON0 = 150.0

def read_world():
    sf = shapefile.Reader(str(SRC / "worldstd" / "std_worldmap.shp"), encoding="latin1")
    fields = [f[0] for f in sf.fields[1:]]
    recs = [dict(zip(fields, r)) for r in sf.iterRecords()]
    feats = []
    for i, sh in enumerate(sf.iterShapes()):
        r = recs[i]
        # continuous longitude; projection is Equidistant Cylindrical (WGS84, central meridian 150)
        parts = list(sh.parts) + [len(sh.points)]
        polygons = []
        for a, b in zip(parts, parts[1:]):
            pts = [((LON0 + math.degrees(x / (R * COS30)), math.degrees(y / R))) for x, y in sh.points[a:b]]
            if len(pts) >= 4:
                polygons.append(pts)
        feats.append({"name": r.get("name", ""), "sovereignt": r.get("sovereignt", ""), "type": r.get("type", ""), "polys": polygons})
    return feats

def feature_color(f):
    name = f["name"]
    if name in ("China", "Spratly Is."):
        return PALETTE[3]
    if name == "Taiwan":
        return PALETTE[3]
    h = int(hashlib.md5(name.encode("utf-8")).hexdigest()[:8], 16)
    return PALETTE[h % len(PALETTE)]

def draw_poly(img, draw, pts, fill, W, H, shift=0.0):
    xy = [((lon + shift + 180.0) / 360.0 * W, (90.0 - lat) / 180.0 * H) for lon, lat in pts]
    if len(xy) >= 3:
        draw.polygon(xy, fill=fill)

def build_fills(feats):
    scale = 2
    W, H = 4096 * scale, 2048 * scale
    img = Image.new("RGB", (W, H), OCEAN)
    draw = ImageDraw.Draw(img)
    for f in feats:
        if f["name"] == "Taiwan":
            continue
        color = feature_color(f)
        for poly in f["polys"]:
            for shift in (-360.0, 0.0, 360.0):
                draw_poly(img, draw, poly, color, W, H, shift)
    img = img.resize((4096, 2048), Image.Resampling.LANCZOS)
    img.save(A / "admin-base-4k.webp", "WEBP", quality=88, method=6)
    print("admin base", round((A / "admin-base-4k.webp").stat().st_size / 1024 / 1024, 2), "MiB")
    # land mask 8K
    scale = 2
    W, H = 8192 * scale, 4096 * scale
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    for f in feats:
        if f["name"] == "Taiwan":
            continue
        for poly in f["polys"]:
            for shift in (-360.0, 0.0, 360.0):
                draw_poly(mask, md, poly, 255, W, H, shift)
    mask = mask.resize((8192, 4096), Image.Resampling.LANCZOS)
    mask.save(A / "admin-landmask-8k.png", "PNG", optimize=True)
    print("admin mask", round((A / "admin-landmask-8k.png").stat().st_size / 1024 / 1024, 2), "MiB")

def build_outlines(feats):
    out = []
    raw = 0
    for f in feats:
        if f["name"] == "Taiwan":
            continue
        for poly in f["polys"]:
            raw += len(poly)
            ring = LineString(poly)
            g = ring.simplify(0.008, preserve_topology=False)
            if g.is_empty:
                continue
            geoms = [g] if g.geom_type == "LineString" else list(g.geoms)
            for gg in geoms:
                flat = []
                for lon, lat in gg.coords:
                    flat.extend((round(lon, 3), round(lat, 3)))
                if len(flat) >= 4:
                    out.append(flat)
    (A / "standard-outlines.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print("std outlines", len(out), "pts", sum(len(x) // 2 for x in out), "raw", raw,
          "MiB", round((A / "standard-outlines.json").stat().st_size / 1024 / 1024, 2))

def build_china(feats):
    f = next(x for x in feats if x["name"] == "China")
    polys = []
    for p in f["polys"]:
        g = Polygon(p).buffer(0)
        if not g.is_empty:
            polys.append(g)
    china = MultiPolygon(polys)
    # Save GeoJSON-ish rings for other scripts.
    data = {"type": "MultiPolygon", "coordinates": [[list(map(list, p.exterior.coords))] for p in polys]}
    (SRC / "standard_china_wgs84.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("china", round(china.area, 2), "parts", len(polys), "bbox", china.bounds)
    return china

def build_ninedash():
    sf = shapefile.Reader(str(SRC / "ninedash" / "九段线.shp"))
    fields = [f[0] for f in sf.fields[1:]]
    print("ninedash fields", fields, "shapes", len(sf.shapes()))
    out = []
    for sh in sf.iterShapes():
        parts = list(sh.parts) + [len(sh.points)]
        for a, b in zip(parts, parts[1:]):
            pts = sh.points[a:b]
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            # The combined GS boundary layer also contains China's land borders.
            # Keep the ten South China Sea dashes (lon > 105E, lat < 30N).
            if not (pts and min(xs) > 105.0 and max(ys) < 30.0 and max(xs) < 130.0):
                continue
            flat = []
            for x, y in pts:
                flat.extend((round(x, 4), round(y, 4)))
            if len(flat) >= 4:
                out.append(flat)
    (A / "nine-dash.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print("nine-dash lines", len(out), "pts", sum(len(x) // 2 for x in out), "bbox",
          (min(x for l in out for x in l[::2]), max(x for l in out for x in l[::2]),
           min(x for l in out for x in l[1::2]), max(x for l in out for x in l[1::2])))

def main():
    feats = read_world()
    print("features", len(feats))
    build_fills(feats)
    build_outlines(feats)
    build_china(feats)
    build_ninedash()

if __name__ == "__main__":
    main()
