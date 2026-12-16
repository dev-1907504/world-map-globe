#!/usr/bin/env python3
"""China internal province/city/county boundary lines from DataV polygons
(GCJ-02 converted to WGS-84, clipped to the standard China outline)."""
import json, math, time
from pathlib import Path
import numpy as np
import shapefile
from shapely.geometry import shape, Polygon, MultiPolygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data-src"
A = ROOT / "assets"
BOUNDS = SRC / "datav_bounds"

_A = 6378245.0
_EE = 0.00669342162296594323

def _out(lng, lat):
    return ~((lng >= 72.004) & (lng <= 137.8347) & (lat >= 0.8293) & (lat <= 55.8271))

def _tlat(x, y):
    ret = -100.0 + 2.0*x + 3.0*y + 0.2*y*y + 0.1*x*y + 0.2*np.sqrt(np.abs(x))
    ret += (20.0*np.sin(6.0*x*np.pi) + 20.0*np.sin(2.0*x*np.pi)) * 2.0/3.0
    ret += (20.0*np.sin(y*np.pi) + 40.0*np.sin(y/3.0*np.pi)) * 2.0/3.0
    ret += (160.0*np.sin(y/12.0*np.pi) + 320*np.sin(y*np.pi/30.0)) * 2.0/3.0
    return ret

def _tlng(x, y):
    ret = 300.0 + x + 2.0*y + 0.1*x*x + 0.1*x*y + 0.1*np.sqrt(np.abs(x))
    ret += (20.0*np.sin(6.0*x*np.pi) + 20.0*np.sin(2.0*x*np.pi)) * 2.0/3.0
    ret += (20.0*np.sin(x*np.pi) + 40.0*np.sin(x/3.0*np.pi)) * 2.0/3.0
    ret += (150.0*np.sin(x/12.0*np.pi) + 300.0*np.sin(x/30.0*np.pi)) * 2.0/3.0
    return ret

def gcj_to_wgs(lon, lat):
    lon = np.asarray(lon, dtype=np.float64); lat = np.asarray(lat, dtype=np.float64)
    dlat = _tlat(lon - 105.0, lat - 35.0)
    dlng = _tlng(lon - 105.0, lat - 35.0)
    radlat = lat / 180.0 * np.pi
    magic = np.sin(radlat); magic = 1 - _EE * magic * magic
    sqrtmagic = np.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1 - _EE)) / (magic * sqrtmagic) * np.pi)
    dlng = (dlng * 180.0) / (_A / sqrtmagic * np.cos(radlat) * np.pi)
    outside = _out(lon, lat)
    wlon = np.where(outside, lon, lon * 2 - (lon + dlng))
    wlat = np.where(outside, lat, lat * 2 - (lat + dlat))
    return wlon, wlat

def transform_geom(geom):
    gt = geom["type"]; c = geom["coordinates"]
    def ring(r):
        a = np.asarray(r, dtype=np.float64)
        lon, lat = gcj_to_wgs(a[:, 0], a[:, 1])
        return np.column_stack([lon, lat]).tolist()
    if gt == "Polygon":
        return {"type": "Polygon", "coordinates": [ring(r) for r in c]}
    if gt == "MultiPolygon":
        return {"type": "MultiPolygon", "coordinates": [[ring(r) for r in p] for p in c]}
    return geom

def load_json(code):
    p = BOUNDS / f"{code}_full.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))

def add_polys(polys, data, require_levels=None):
    if not data:
        return 0
    n = 0
    for f in data.get("features", []):
        p = f.get("properties") or {}
        if require_levels and p.get("level") not in require_levels:
            continue
        g = f.get("geometry")
        if not g:
            continue
        try:
            shp = shape(transform_geom(g))
            if shp.is_empty:
                continue
            if shp.geom_type == "Polygon":
                shp = MultiPolygon([shp])
            if shp.geom_type != "MultiPolygon":
                continue
            polys.extend(list(shp.geoms))
            n += 1
        except Exception as e:
            print("geom fail", p.get("adcode"), e)
    return n

def main():
    china_gj = json.loads((SRC / "standard_china_wgs84.json").read_text())
    china = shape({"type": "MultiPolygon", "coordinates": [[[list(pt) for pt in ring] for ring in poly] for poly in china_gj["coordinates"]]})
    inner = china.buffer(-0.012)
    print("china bbox", china.bounds)
    top = load_json(100000)
    provinces = top["features"]
    prov_polys = []
    city_polys = []
    county_polys = []
    # Province polygons from top-level; city/county from nested files.
    n_prov = 0
    for f in top.get("features", []):
        p = f.get("properties") or {}
        if p.get("level") == "province":
            n_prov += add_polys(prov_polys, {"features": [f]})
    print("province features", n_prov)
    for pf in provinces:
        p = pf["properties"]
        try:
            code = int(p["adcode"])
        except Exception:
            continue
        if p.get("name") == "台湾省":
            continue
        pdata = load_json(code)
        if not pdata:
            print("no province file", code, p.get("name"))
            continue
        for f in pdata.get("features", []):
            fp = f["properties"]; level = fp.get("level"); ccode = int(fp["adcode"])
            if level == "city":
                add_polys(city_polys, {"features": [f]})
                cdata = load_json(ccode) if (fp.get("childrenNum") or 0) > 0 else None
                if cdata:
                    add_polys(county_polys, cdata)
                else:
                    # no county children (e.g. 东莞/中山 or direct county-level city)
                    add_polys(county_polys, {"features": [f]})
            elif level in ("district", "county"):
                add_polys(county_polys, {"features": [f]})
            # province-level "city" includes direct county-level cities; treat as county too?
    print("city polys", len(city_polys), "county polys", len(county_polys))
    # Taiwan county lines from Natural Earth Admin-1 lines (county-level)
    twn_lines = []
    sf = shapefile.Reader(str(SRC / "admin1lines10" / "ne_10m_admin_1_states_provinces_lines.shp"))
    fields = [x[0] for x in sf.fields[1:]]
    idx = fields.index("ADM0_A3")
    raw = 0
    for sh, rec in zip(sf.iterShapes(), sf.iterRecords()):
        if rec[idx] != "TWN":
            continue
        ends = list(sh.parts) + [len(sh.points)]
        for a, b in zip(ends, ends[1:]):
            pts = [(p[0], p[1]) for p in sh.points[a:b]]
            raw += len(pts)
            if len(pts) >= 2:
                twn_lines.append(pts)
    print("taiwan NE lines raw", raw)

    def make_lines(polys, tol, label, extra_lines=None):
        t0 = time.time()
        out = []
        raw_count = 0
        for p in polys:
            if p.is_empty:
                continue
            raw_count += 1
            g = p.boundary.intersection(inner)
            if g.is_empty:
                continue
            g = g.simplify(tol, preserve_topology=False)
            geoms = [g] if g.geom_type in ("LineString", "LinearRing") else list(getattr(g, "geoms", []))
            for gg in geoms:
                if gg.geom_type not in ("LineString", "LinearRing"):
                    continue
                flat = []
                for lon, lat in gg.coords:
                    flat.extend((round(lon, 3), round(lat, 3)))
                if len(flat) >= 4:
                    out.append(flat)
        if extra_lines:
            extra = unary_union([shape({"type": "LineString", "coordinates": l}) for l in extra_lines])
            for gg in getattr(extra.intersection(inner).simplify(tol, preserve_topology=False), "geoms", []):
                if gg.geom_type not in ("LineString", "LinearRing"):
                    continue
                flat = []
                for lon, lat in gg.coords:
                    flat.extend((round(lon, 3), round(lat, 3)))
                if len(flat) >= 4:
                    out.append(flat)
        print(label, "rings", raw_count, "parts", len(out), "pts", sum(len(x)//2 for x in out), "sec", round(time.time()-t0,1), flush=True)
        return out

    province = make_lines(prov_polys, 0.005, "province")
    city = make_lines(city_polys, 0.005, "city")
    county = make_lines(county_polys, 0.004, "county", extra_lines=twn_lines)
    out = {"province": province, "city": city, "county": county}
    (A / "china-admin-lines.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print("wrote", A / "china-admin-lines.json", round((A / "china-admin-lines.json").stat().st_size / 1024 / 1024, 2), "MiB")

if __name__ == "__main__":
    main()
