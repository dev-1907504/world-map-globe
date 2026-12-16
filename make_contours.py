#!/usr/bin/env python3
"""Sparse vector contours for terrain mode: 2000 m intervals, smoothed DEM."""
import json, math
from pathlib import Path
import numpy as np
import contourpy
from shapely.geometry import LineString
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data-src"
OUT = ROOT / "assets" / "terrain-contours.json"

def build(dem_path, lon0, lon1, lat0, lat1, interval, tol, sigma, min_len):
    dem = np.load(dem_path)
    dem = gaussian_filter(dem.astype(np.float32), sigma=sigma, mode="nearest")
    H, W = dem.shape
    cg = contourpy.contour_generator(z=dem, name="serial", line_type="Separate")
    lines = []
    for lev in range(interval, 9000, interval):
        for line in cg.lines(lev):
            if len(line) < 2:
                continue
            pts = [(lon0 + (float(x) + 0.5) / W * (lon1 - lon0),
                    lat1 - (float(y) + 0.5) / H * (lat1 - lat0)) for x, y in line]
            g = LineString(pts).simplify(tol, preserve_topology=False)
            if g.is_empty:
                continue
            geoms = [g] if g.geom_type == "LineString" else list(g.geoms)
            for gg in geoms:
                if gg.length < min_len:
                    continue
                flat = []
                for lon, lat in gg.coords:
                    flat.extend((round(lon, 2), round(lat, 2)))
                if len(flat) >= 4:
                    lines.append(flat)
    return lines

def main():
    asia = build(SRC / "dem_asia_8k.npy", 40, 160, 0, 60, 1000, 0.006, 2.0, 0.9)
    glob = build(SRC / "dem_global_8k.npy", -180, 180, -90, 90, 2000, 0.02, 1.2, 0.8)
    print("asia", len(asia), sum(len(x)//2 for x in asia))
    print("global", len(glob), sum(len(x)//2 for x in glob))
    OUT.write_text(json.dumps({"asia": asia, "global": glob}, separators=(",", ":")), encoding="utf-8")
    print("wrote", OUT, round(OUT.stat().st_size / 1024 / 1024, 2), "MiB")

if __name__ == "__main__":
    main()
