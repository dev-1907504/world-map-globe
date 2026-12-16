#!/usr/bin/env python3
"""Build the administrative-mode base map and vector boundary datasets.

Outputs:
  assets/admin-base-4k.webp     pastel political map (natural earth admin0)
  assets/admin-landmask-8k.png  land/ocean mask for deep-zoom two-tone fills
  assets/admin-lines.json       coastline, admin-1 boundaries, national borders
"""
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw
import shapefile
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data-src"
OUT_IMG = ROOT / "assets" / "admin-base-4k.webp"
OUT_MASK = ROOT / "assets" / "admin-landmask-8k.png"
OUT_LINES = ROOT / "assets" / "admin-lines.json"

# Soft, map-like colours. Ocean is a very light blue; land gets pastel fills.
OCEAN = (211, 231, 247)
PALETTE = [
    (250, 228, 188), (204, 234, 202), (248, 211, 206), (204, 223, 248),
    (238, 230, 181), (225, 211, 244), (213, 236, 201), (246, 218, 186),
]


def fill_map():
    data = json.loads((SRC / "ne_10m_admin_0_countries.geojson").read_text(encoding="utf-8"))
    scale = 2
    W, H = 4096 * scale, 2048 * scale
    img = Image.new("RGB", (W, H), OCEAN)
    draw = ImageDraw.Draw(img)
    for feature in data["features"]:
        p = feature["properties"]
        geom = feature["geometry"]
        # Skip Antarctica? Keep it as a pale landmass; it helps the globe look complete.
        try:
            mc = int(p.get("MAPCOLOR7") or 0) - 1
        except Exception:
            mc = 0
        color = PALETTE[(mc if mc >= 0 else (abs(hash(p.get("ISO_A3", "X"))) % len(PALETTE))) % len(PALETTE)]
        if p.get("ISO_A3") == "ATA":
            color = (241, 247, 253)
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        for poly in polys:
            ring = poly[0]
            pts = []
            for lon, lat in ring:
                x = (lon + 180.0) / 360.0 * W
                y = (90.0 - lat) / 180.0 * H
                pts.append((x, y))
            if len(pts) >= 3:
                draw.polygon(pts, fill=color)
    img = img.resize((4096, 2048), Image.Resampling.LANCZOS)
    img.save(OUT_IMG, "WEBP", quality=88, method=6)
    print("base", OUT_IMG, round(OUT_IMG.stat().st_size / 1024 / 1024, 2), "MiB")


def fill_mask():
    """8K land/ocean mask (white = land), used to give the deep-zoom admin map
    crisp two-tone fills while keeping vector coastlines on top."""
    data = json.loads((SRC / "ne_10m_admin_0_countries.geojson").read_text(encoding="utf-8"))
    scale = 2
    W, H = 8192 * scale, 4096 * scale
    img = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(img)
    for feature in data["features"]:
        geom = feature["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        for poly in polys:
            ring = poly[0]
            pts = [((lon + 180.0) / 360.0 * W, (90.0 - lat) / 180.0 * H) for lon, lat in ring]
            if len(pts) >= 3:
                draw.polygon(pts, fill=255)
    img = img.resize((8192, 4096), Image.Resampling.LANCZOS)
    img.save(OUT_MASK, "PNG", optimize=True)
    print("mask", OUT_MASK, round(OUT_MASK.stat().st_size / 1024 / 1024, 2), "MiB")


def read_polylines(shp_path, tol):
    sf = shapefile.Reader(str(shp_path))
    out = []
    raw = 0
    for sh in sf.iterShapes():
        parts = list(sh.parts) + [len(sh.points)]
        for a, b in zip(parts, parts[1:]):
            pts = [(p[0], p[1]) for p in sh.points[a:b]]
            raw += len(pts)
            if len(pts) < 2:
                continue
            line = LineString(pts)
            g = line.simplify(tol, preserve_topology=False)
            if g.is_empty:
                continue
            geoms = [g] if g.geom_type == "LineString" else list(g.geoms)
            for gg in geoms:
                flat = []
                for lon, lat in gg.coords:
                    flat.extend((round(lon, 3), round(lat, 3)))
                if len(flat) >= 4:
                    out.append(flat)
    return out, raw


def read_geojson_border_lines(path, tol):
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    raw = 0
    for feature in data["features"]:
        if feature["properties"].get("TYPE") != "Land":
            continue
        geom = feature["geometry"]
        parts = [geom["coordinates"]] if geom["type"] == "LineString" else geom["coordinates"]
        for part in parts:
            raw += len(part)
            if len(part) < 2:
                continue
            line = LineString([(lon, lat) for lon, lat in part]).simplify(tol, preserve_topology=False)
            geoms = [line] if line.geom_type == "LineString" else list(line.geoms)
            for g in geoms:
                flat = []
                for lon, lat in g.coords:
                    flat.extend((round(lon, 3), round(lat, 3)))
                if len(flat) >= 4:
                    out.append(flat)
    return out, raw


def main():
    fill_map()
    fill_mask()
    datasets = {
        "coast": read_polylines(SRC / "coast" / "ne_10m_coastline.shp", 0.008),
        "admin1": read_polylines(SRC / "admin1lines10" / "ne_10m_admin_1_states_provinces_lines.shp", 0.008),
        "borders": read_geojson_border_lines(SRC / "ne_10m_admin_0_boundary_lines_land.geojson", 0.008),
    }
    obj = {}
    for name, (lines, raw) in datasets.items():
        obj[name] = lines
        print(name, "raw points", raw, "simplified points", sum(len(x) // 2 for x in lines), "lines", len(lines))
    OUT_LINES.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
    print("lines", OUT_LINES, round(OUT_LINES.stat().st_size / 1024 / 1024, 2), "MiB")


if __name__ == "__main__":
    main()
