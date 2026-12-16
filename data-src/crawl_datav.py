#!/usr/bin/env python3
"""Fetch Chinese province/city/county centers from DataV GeoAtlas (for preview labels)."""
import json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE = "https://geo.datav.aliyun.com/areas_v3/bound/{code}_full.json"
UA = {"User-Agent": "Mozilla/5.0 (globe-preview data prep)"}
OUT = Path("datav_admin.json")

def fetch(code):
    url = BASE.format(code=code)
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                return code, json.loads(r.read().decode("utf-8"))
        except Exception as e:
            last = e
            time.sleep(1.0 + attempt)
    print("FAIL", code, last, flush=True)
    return code, None

def props(f):
    p = f.get("properties") or {}
    return {
        "code": p.get("adcode"),
        "name": (p.get("name") or "").strip(),
        "center": p.get("center"),
        "centroid": p.get("centroid"),
        "level": p.get("level"),
        "children": p.get("childrenNum") or 0,
    }

def main():
    _, top = fetch(100000)
    provinces = [props(f) for f in top["features"]]
    provinces = [p for p in provinces if p["name"] and str(p["code"]).endswith("0000")]
    print("provinces", len(provinces), flush=True)

    # province -> its direct children
    childq = [(p["code"], "prov") for p in provinces if p["children"] > 0]
    sub = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(fetch, code): (code, "prov") for code, _ in childq}
        for fut in as_completed(futs):
            code, data = fut.result()
            if data:
                sub[code] = [props(f) for f in data.get("features", [])]
    print("province files", len(sub), flush=True)

    # city -> county children
    city_codes = []
    for items in sub.values():
        for p in items:
            if p["children"] > 0 and p["level"] in ("city", "district", "county", "province"):
                # For municipalities, children are districts; their own children usually 0.
                if p["level"] == "city":
                    city_codes.append(p["code"])
    county_sub = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(fetch, code): code for code in city_codes}
        for fut in as_completed(futs):
            code, data = fut.result()
            if data:
                county_sub[code] = [props(f) for f in data.get("features", [])]
    print("city files", len(county_sub), flush=True)

    records = {"provinces": [], "cities": [], "counties": []}
    for p in provinces:
        records["provinces"].append({**p, "name": p["name"]})
        for c in sub.get(p["code"], []):
            if c["level"] == "city":
                records["cities"].append({**c, "province": p["code"]})
                for d in county_sub.get(c["code"], []):
                    records["counties"].append({**d, "province": p["code"], "city": c["code"]})
            else:
                # municipalities (districts directly under province) or direct county-level units
                if c["level"] in ("district", "county"):
                    records["counties"].append({**c, "province": p["code"], "city": None})
                elif c["level"] == "city":
                    pass
    for k, v in records.items():
        print(k, len(v), flush=True)
    OUT.write_text(json.dumps(records, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("wrote", OUT, OUT.stat().st_size, flush=True)

if __name__ == "__main__":
    main()
