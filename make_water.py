#!/usr/bin/env python3
"""Build terrain-mode hydrography lines: Natural Earth 1:10m rivers and lake
centerlines (canals excluded), simplified and annotated with min_zoom/scalerank."""
import json
from pathlib import Path
import shapefile
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets" / "terrain-water.json"
SHP = ROOT / "data-src" / "rivers10" / "ne_10m_rivers_lake_centerlines.shp"


def main():
    sf = shapefile.Reader(str(SHP))
    fields = [f[0] for f in sf.fields[1:]]
    fi = {name: i for i, name in enumerate(fields)}
    parts_out = []
    raw = 0
    for sh, rec in zip(sf.iterShapes(), sf.iterRecords()):
        fcla = rec[fi["featurecla"]]
        if fcla == "Canal":
            continue
        min_zoom = float(rec[fi["min_zoom"]] or 0)
        rank = int(rec[fi["scalerank"]] or 9)
        ends = list(sh.parts) + [len(sh.points)]
        for a, b in zip(ends, ends[1:]):
            pts = [(p[0], p[1]) for p in sh.points[a:b]]
            raw += len(pts)
            if len(pts) < 2:
                continue
            line = LineString(pts)
            g = line.simplify(0.004, preserve_topology=False)
            if g.is_empty:
                continue
            geoms = [g] if g.geom_type == "LineString" else list(g.geoms)
            for gg in geoms:
                flat = []
                for lon, lat in gg.coords:
                    flat.extend((round(lon, 3), round(lat, 3)))
                if len(flat) >= 4:
                    parts_out.append({"m": round(min_zoom, 2), "s": rank, "p": flat})
    OUT.write_text(json.dumps({"rivers": parts_out}, separators=(",", ":")), encoding="utf-8")
    print("rivers parts", len(parts_out), "raw points", raw,
          "simplified points", sum(len(x["p"]) // 2 for x in parts_out),
          "MiB", round(OUT.stat().st_size / 1024 / 1024, 2))


if __name__ == "__main__":
    main()
