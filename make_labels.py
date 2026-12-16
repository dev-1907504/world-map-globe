#!/usr/bin/env python3
"""Build all label layers for the v0.3 preview.

Layers (drawn in this order by the page):
  0 country labels       Natural Earth 1:10m Admin 0 (Chinese names)
  2 China provinces      Natural Earth Admin 1 label points
  3 China cities         DataV GeoAtlas centers, short names from AreaCity (MIT)
  1 foreign provinces    Natural Earth 1:10m Admin 1 + curated UK countries
  4 counties/districts   DataV GeoAtlas (mainland + HK/Macau), Natural Earth TWN Admin 1

Data licenses: Natural Earth is public domain. DataV GeoAtlas is used here for
preview label centers; replace with an official/open dataset before release.
"""
import csv
import json
import math
from pathlib import Path

import shapefile
from opencc import OpenCC

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data-src"
OUT = ROOT / "assets" / "labels.json"
CC = OpenCC("t2s")

SUFFIXES = sorted([
    "特别行政区", "特别自治道", "特别自治市", "特别市", "广域市", "自治区",
    "自治州", "自治县", "自治旗", "边疆区", "共和国", "地区", "省", "州",
    "县", "市", "府", "都", "道", "区", "盟", "旗",
], key=len, reverse=True)

K_COUNTRY, K_ADMIN1, K_PROVINCE, K_CITY, K_COUNTY = 0, 1, 2, 3, 4


def short_zh(name: str) -> str:
    name = CC.convert((name or "").strip())
    if not name:
        return name
    if name == "北海道":
        return name
    for suffix in SUFFIXES:
        if name.endswith(suffix) and len(name) - len(suffix) >= 2:
            return name[: -len(suffix)]
    return name


# GCJ-02 -> WGS-84 (standard approximate inverse; accurate to a few metres).
_A = 6378245.0
_EE = 0.00669342162296594323


def _out_of_china(lng, lat):
    return not (72.004 <= lng <= 137.8347 and 0.8293 <= lat <= 55.8271)


def _transform_lat(x, y):
    ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    return ret


def _transform_lng(x, y):
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    return ret


def gcj02_to_wgs84(lng, lat):
    if _out_of_china(lng, lat):
        return lng, lat
    dlat = _transform_lat(lng - 105.0, lat - 35.0)
    dlng = _transform_lng(lng - 105.0, lat - 35.0)
    radlat = lat / 180.0 * math.pi
    magic = math.sin(radlat)
    magic = 1 - _EE * magic * magic
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1 - _EE)) / (magic * sqrtmagic) * math.pi)
    dlng = (dlng * 180.0) / (_A / sqrtmagic * math.cos(radlat) * math.pi)
    return lng - dlng, lat - dlat


def label(zh, x, y, z, m, k, t=0, p=0):
    return {"zh": zh, "x": round(x, 3), "y": round(y, 3), "z": round(z, 2), "m": round(m, 2), "k": k, "t": t, "p": p}


def load_country_codes():
    data = json.loads((SRC / "ne_10m_admin_0_countries.geojson").read_text(encoding="utf-8"))
    allowed_types = {"Sovereign country", "Country", "Sovereignty"}
    blocked = {"TWN", "ATA", "HKG", "MAC", "GRL"}
    allowed = set()
    for f in data["features"]:
        p = f["properties"]
        if p["TYPE"] in allowed_types and p["ISO_A3"] not in blocked:
            allowed.add(p["ADM0_A3"])
            allowed.add(p["ISO_A3"])
    return data, allowed, allowed_types, blocked


def country_labels(data, allowed_types, blocked):
    short = {
        "中华人民共和国": "中国", "大韩民国": "韩国", "朝鲜民主主义人民共和国": "朝鲜",
        "蒙古国": "蒙古", "阿拉伯联合酋长国": "阿联酋", "波斯尼亚和黑塞哥维那": "波黑",
        "中非共和国": "中非",
    }
    min_zoom = {2: 1.0, 3: 1.32, 4: 1.7}
    out = []
    for f in data["features"]:
        p = f["properties"]
        rank = p["LABELRANK"]
        if rank not in min_zoom or p["TYPE"] not in allowed_types:
            continue
        if p["ISO_A3"] in blocked or p["ADM0_A3"] in blocked:
            continue
        zh = short.get(p["NAME_ZH"], CC.convert(p["NAME_ZH"]))
        out.append(label(zh, p["LABEL_X"], p["LABEL_Y"], min_zoom[rank], 7.6, K_COUNTRY,
                         t=rank, p=int(p.get("POP_EST") or 0)))
    out.sort(key=lambda d: (d["k"], d["t"], -d["p"]))
    return out


def admin1_labels():
    sf = shapefile.Reader(str(SRC / "admin1" / "ne_10m_admin_1_states_provinces"))
    fields = [f[0] for f in sf.fields[1:]]
    recs = [dict(zip(fields, r)) for r in sf.iterRecords()]
    return recs


def build_admin1(recs, allowed_country_codes):
    out = []
    for r in recs:
        code = r.get("adm0_a3") or ""
        if code in {"CHN", "TWN", "HKG", "MAC", "GBR", "GRL"}:
            continue
        if code not in allowed_country_codes:
            continue
        zh_raw = r.get("name_zh") or ""
        if not zh_raw:
            continue
        rank = r.get("labelrank") or 0
        min_label = r.get("min_label") or 8.0
        if rank > 8 or min_label > 11.2:
            continue
        zh = short_zh(zh_raw)
        if not zh:
            continue
        out.append(label(zh, r["longitude"], r["latitude"], max(3.2, min_label), 60.0, K_ADMIN1,
                         t=rank))
    # Natural Earth's UK admin1 layer contains 232 local districts; use the
    # four constituent countries instead (more useful for school geography).
    for zh, x, y in [("英格兰", -1.5, 52.8), ("苏格兰", -4.0, 56.7),
                     ("威尔士", -3.7, 52.3), ("北爱尔兰", -6.7, 54.6)]:
        out.append(label(zh, x, y, 3.8, 60.0, K_ADMIN1, t=2))
    out.sort(key=lambda d: (d["k"], d["t"], d["z"], len(d["zh"]), -d["y"]))
    return out


def build_china(recs, country_data, allowed_types, blocked):
    # ---- province labels: Natural Earth CHN label points (better placed than DataV centers) ----
    out = []
    ne_province_names = {
        "新疆维吾尔自治区", "西藏自治区", "内蒙古自治区", "甘肃省", "云南省", "黑龙江省",
        "吉林省", "辽宁省", "广西壮族自治区", "广东省", "海南省", "福建省", "浙江省",
        "上海市", "江苏省", "山东省", "河北省", "天津市", "北京市", "四川省", "重庆市",
        "贵州省", "湖南省", "宁夏回族自治区", "陕西省", "青海省", "山西省", "江西省",
        "河南省", "湖北省", "安徽省",
    }
    ne_provs = []
    for r in recs:
        if r.get("adm0_a3") == "CHN" and r.get("name_zh") in ne_province_names:
            zh = short_zh(r["name_zh"])
            ne_provs.append({"zh": zh, "x": r["longitude"], "y": r["latitude"],
                             "code": None, "type": r.get("type_en")})
            out.append(label(zh, r["longitude"], r["latitude"], 2.4, 60.0, K_PROVINCE, t=2))

    data = json.loads((SRC / "datav_admin.json").read_text(encoding="utf-8"))

    # ---- short city names from AreaCity (CC-BY? MIT; names only) ----
    short_by_ext = {}
    with open(SRC / "areacity" / "ok_data_level3.csv", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            if row["deep"] in ("0", "1"):
                short_by_ext[row["ext_id"]] = row["name"].strip()

    def used_coord(item):
        c = item.get("centroid") or item.get("center")
        if not c:
            return None
        lng, lat = gcj02_to_wgs84(float(c[0]), float(c[1]))
        return lng, lat

    # ---- special province labels HK / Macau / Taiwan (DataV) ----
    for p in data["provinces"]:
        if p["name"] in ("香港特别行政区", "澳门特别行政区", "台湾省"):
            xy = used_coord(p)
            if xy:
                out.append(label(short_zh(p["name"]), xy[0], xy[1], 2.4, 60.0, K_PROVINCE, t=2))

    # ---- cities ----
    for c in data["cities"]:
        xy = used_coord(c)
        if not xy:
            continue
        ext = f"{int(c['code']):06d}000000"
        short = short_by_ext.get(ext)
        if not short:
            short = short_zh(c["name"])
        out.append(label(short, xy[0], xy[1], 5.2, 60.0, K_CITY, t=3))

    # ---- counties / districts ----
    for c in data["counties"]:
        xy = used_coord(c)
        if not xy:
            continue
        z = 10.2 if c.get("province") in (810000, 820000) else 12.0
        out.append(label(c["name"], xy[0], xy[1], z, 60.0, K_COUNTY, t=4))

    # ---- Taiwan cities/counties from Natural Earth Admin 1 ----
    for r in recs:
        if r.get("adm0_a3") == "TWN" and r.get("name_zh"):
            out.append(label(CC.convert(r["name_zh"]), r["longitude"], r["latitude"],
                             9.2, 60.0, K_COUNTY, t=4))

    # group order: country, China province, China city, foreign admin1, county.
    # This list only contains China-layer entries, ordered by kind.
    kind_order = {K_PROVINCE: 1, K_CITY: 2, K_COUNTY: 3}
    out.sort(key=lambda d: (kind_order[d["k"]], d["t"], len(d["zh"]), -d["y"]))
    return out


def main():
    country_data, allowed, allowed_types, blocked = load_country_codes()
    recs = admin1_labels()
    labels = []
    labels += country_labels(country_data, allowed_types, blocked)
    labels += build_china(recs, country_data, allowed_types, blocked)
    labels += build_admin1(recs, allowed)
    # Final draw order: local layers first at high zoom, country labels last
    # so they fill gaps instead of blocking province/city/county names.
    order = {K_PROVINCE: 0, K_ADMIN1: 1, K_CITY: 2, K_COUNTY: 3, K_COUNTRY: 4}
    labels.sort(key=lambda d: (order[d["k"]], d["t"], len(d["zh"]), -d["y"]))
    OUT.write_text(json.dumps(labels, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    from collections import Counter
    print("labels", len(labels), "kinds", dict(Counter(d["k"] for d in labels)))
    print("size", OUT.stat().st_size)
    print("min/max z per kind:")
    for k in sorted(order):
        zs = [d["z"] for d in labels if d["k"] == k]
        print(" ", k, min(zs), max(zs), len(zs))


if __name__ == "__main__":
    main()
