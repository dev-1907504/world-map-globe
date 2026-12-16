#!/usr/bin/env python3
"""Append physical-geography labels (terrain mode) to labels.json.

Sources: Natural Earth 1:10m geography_regions_polys, geography_marine_polys,
rivers_lake_centerlines, lakes, with Chinese names and a small curated override
list for common Chinese textbook names.
"""
import json, math
from pathlib import Path
import shapefile
from shapely.geometry import shape, Polygon, MultiPolygon
from opencc import OpenCC

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data-src"
A = ROOT / "assets"
CC = OpenCC("t2s")

OVERRIDE = {
    "安地斯山脉": "安第斯山脉", "洛矶山脉": "落基山脉", "大漠": "戈壁沙漠",
    "中央平原": "恒河平原", "阿尔卑斯山": "阿尔卑斯山脉", "衣索比亚高原": "埃塞俄比亚高原",
    "亚马逊盆地": "亚马孙平原", "亚马逊平原": "亚马孙平原", "亚马孙盆地": "亚马孙平原",
    "北西伯利亚低地": "北西伯利亚低地", "东西伯利亚山地": "东西伯利亚山地",
    "澳大利亚阿尔卑斯山脉": "澳大利亚阿尔卑斯山脉",
}

def conv(s):
    s = CC.convert((s or "").strip())
    return OVERRIDE.get(s, s)

def z_from_rank(rank, base=1.05, step=0.35, cap=12.0):
    try: r = int(rank)
    except Exception: r = 6
    return round(min(cap, base + max(0, r - 1) * step), 2)

def t_from_rank(rank):
    try: r = int(rank)
    except Exception: r = 6
    return 1 if r <= 1 else 2 if r <= 3 else 3 if r <= 5 else 4

def label_point(geom):
    if geom.is_empty:
        return None
    if geom.geom_type == "MultiPolygon":
        parts = list(geom.geoms)
        geom = max(parts, key=lambda p: p.area)
    if geom.geom_type != "Polygon":
        geom = geom.buffer(0)
        if geom.geom_type == "MultiPolygon":
            geom = max(geom.geoms, key=lambda p: p.area)
    if geom.is_empty or geom.geom_type != "Polygon":
        return None
    pt = geom.centroid
    if not geom.contains(pt):
        pt = geom.representative_point()
    return pt.x, pt.y

def poly_geom(sh):
    parts = list(sh.parts) + [len(sh.points)]
    polys = []
    for a, b in zip(parts, parts[1:]):
        pts = [(p[0], p[1]) for p in sh.points[a:b]]
        if len(pts) >= 4:
            g = Polygon(pts).buffer(0)
            if not g.is_empty:
                polys.append(g)
    if not polys:
        return None
    return MultiPolygon(polys) if len(polys) > 1 else polys[0]

def add_region_labels(out, seen):
    sf = shapefile.Reader(str(SRC / "phys_labels" / "geography_regions_polys" / "ne_10m_geography_regions_polys.shp"))
    fields = [f[0] for f in sf.fields[1:]]; fi = {k: i for i, k in enumerate(fields)}
    want = {"Range/mtn", "Plateau", "Plain", "Basin", "Desert", "Lowland", "Peninsula", "Island", "Island group", "Continent"}
    n = 0
    for sh, rec in zip(sf.iterShapes(), sf.iterRecords()):
        fcla = rec[fi["FEATURECLA"]]
        if fcla not in want:
            continue
        rank = rec[fi["SCALERANK"]]
        zh = conv(rec[fi["NAME_ZH"]])
        if not zh:
            continue
        # keep the label set manageable: islands/capes only if reasonably important
        if fcla in ("Island", "Island group") and int(rank or 9) > 5:
            continue
        if fcla == "Continent":
            z = 1.0; t = 1
        else:
            z = z_from_rank(rank, base=0.95, step=0.35)
            t = t_from_rank(rank)
        geom = poly_geom(sh)
        if geom is None:
            continue
        pt = label_point(geom)
        if not pt:
            continue
        key = ("L", zh)
        if key in seen:
            continue
        seen.add(key)
        out.append({"zh": zh, "x": round(pt[0], 3), "y": round(pt[1], 3), "z": z, "m": 60.0,
                    "k": 5, "t": t, "p": int(rank or 0)})
        n += 1
    print("region labels", n)

def add_marine_labels(out, seen):
    sf = shapefile.Reader(str(SRC / "phys_labels" / "geography_marine_polys" / "ne_10m_geography_marine_polys.shp"))
    fields = [f[0] for f in sf.fields[1:]]; fi = {k: i for i, k in enumerate(fields)}
    want = {"ocean", "sea", "gulf", "bay", "strait", "channel", "sound"}
    n = 0
    for sh, rec in zip(sf.iterShapes(), sf.iterRecords()):
        fcla = rec[fi["featurecla"]]
        if fcla not in want:
            continue
        rank = rec[fi["scalerank"]]
        zh = conv(rec[fi["name_zh"]])
        if not zh:
            continue
        if int(rank or 9) > 6:
            continue
        geom = poly_geom(sh)
        if geom is None:
            continue
        pt = label_point(geom)
        if not pt:
            continue
        key = ("W", zh)
        if key in seen:
            continue
        seen.add(key)
        out.append({"zh": zh, "x": round(pt[0], 3), "y": round(pt[1], 3),
                    "z": z_from_rank(rank, base=1.0, step=0.38), "m": 60.0,
                    "k": 6, "t": t_from_rank(rank), "p": int(rank or 0)})
        n += 1
    print("marine labels", n)

def add_river_labels(out, seen):
    sf = shapefile.Reader(str(SRC / "rivers10" / "ne_10m_rivers_lake_centerlines.shp"))
    fields = [f[0] for f in sf.fields[1:]]; fi = {k: i for i, k in enumerate(fields)}
    best = {}
    for sh, rec in zip(sf.iterShapes(), sf.iterRecords()):
        if rec[fi["featurecla"]] != "River":
            continue
        zh = conv(rec[fi["name_zh"]])
        if not zh:
            continue
        rank = int(rec[fi["scalerank"]] or 9)
        if rank > 4:
            continue
        ends = list(sh.parts) + [len(sh.points)]
        for a, b in zip(ends, ends[1:]):
            pts = sh.points[a:b]
            if len(pts) < 2:
                continue
            length = sum(math.hypot(pts[i+1][0]-pts[i][0], pts[i+1][1]-pts[i][1]) for i in range(len(pts)-1))
            prev = best.get(zh)
            if prev is None or length > prev[0]:
                # label near the middle of the longest part
                idx = len(pts) // 2
                best[zh] = (length, pts[idx][0], pts[idx][1], rank, rec[fi["name"]])
    n = 0
    for zh, (length, x, y, rank, name) in sorted(best.items(), key=lambda kv: -kv[1][0]):
        key = ("R", zh)
        if key in seen:
            continue
        seen.add(key)
        out.append({"zh": zh, "x": round(x, 3), "y": round(y, 3),
                    "z": round(min(12.0, 1.55 + max(0, rank - 1) * 0.62), 2), "m": 60.0,
                    "k": 6, "t": 1 if rank <= 2 else 2 if rank <= 4 else 3, "p": rank})
        n += 1
    print("river labels", n)

def add_lake_labels(out, seen):
    sf = shapefile.Reader(str(SRC / "lakes10" / "ne_10m_lakes.shp"))
    fields = [f[0] for f in sf.fields[1:]]; fi = {k: i for i, k in enumerate(fields)}
    n = 0
    for sh, rec in zip(sf.iterShapes(), sf.iterRecords()):
        zh = conv(rec[fi["name_zh"]])
        if not zh:
            continue
        rank = int(rec[fi["scalerank"]] or 9)
        if rank > 4:
            continue
        geom = poly_geom(sh)
        if geom is None:
            continue
        pt = label_point(geom)
        if not pt:
            continue
        key = ("K", zh)
        if key in seen:
            continue
        seen.add(key)
        out.append({"zh": zh, "x": round(pt[0], 3), "y": round(pt[1], 3),
                    "z": round(min(12.0, 1.3 + rank * 0.55), 2), "m": 60.0,
                    "k": 6, "t": 1 if rank <= 2 else 2 if rank <= 4 else 3, "p": rank})
        n += 1
    print("lake labels", n)

def main():
    data = json.loads((A / "labels-admin-v06.json").read_text())
    # Work from the admin-only labels so that physical labels are not duplicated.
    out = [x for x in data if x["k"] < 5]
    seen = set()
    add_region_labels(out, seen)
    add_marine_labels(out, seen)
    add_river_labels(out, seen)
    add_lake_labels(out, seen)
    # A few key features that the NE layer names differently / lacks.
    manual = [
        ("青藏高原", 88.0, 33.0, 1.0, 5, 1), ("喜马拉雅山脉", 84.0, 29.0, 1.0, 5, 1),
        ("天山山脉", 84.0, 42.0, 1.0, 5, 1), ("昆仑山脉", 84.0, 36.0, 1.55, 5, 2),
        ("内蒙古高原", 112.0, 42.0, 1.8, 5, 2), ("云贵高原", 104.0, 26.0, 1.7, 5, 2),
        ("东北平原", 124.5, 45.2, 1.55, 5, 2), ("华北平原", 116.0, 36.0, 1.6, 5, 2),
        ("长江中下游平原", 117.0, 31.0, 1.8, 5, 2), ("东南丘陵", 117.5, 26.0, 2.0, 5, 3),
        ("塔克拉玛干沙漠", 83.0, 39.0, 1.8, 5, 2), ("古尔班通古特沙漠", 87.5, 45.2, 2.2, 5, 3),
        ("准噶尔盆地", 87.0, 45.0, 1.8, 5, 2), ("柴达木盆地", 94.0, 37.0, 2.0, 5, 3),
        ("四川盆地", 105.0, 30.5, 1.7, 5, 2), ("东南丘陵", 117.5, 26.0, 2.0, 5, 3),
        ("大兴安岭", 123.0, 49.0, 2.0, 5, 2), ("小兴安岭", 128.0, 48.0, 2.2, 5, 3),
        ("长白山脉", 127.0, 42.0, 2.2, 5, 2), ("太行山脉", 113.5, 36.5, 2.2, 5, 3),
        ("秦岭", 108.0, 34.0, 2.2, 5, 3), ("横断山脉", 100.0, 28.0, 2.0, 5, 2),
        ("祁连山脉", 98.0, 38.5, 2.1, 5, 3), ("阿尔泰山脉", 90.0, 48.0, 2.0, 5, 2),
        ("帕米尔高原", 73.5, 38.5, 2.0, 5, 2), ("黄土高原", 108.0, 37.0, 1.6, 5, 2),
        ("台湾岛", 121.0, 23.7, 1.0, 5, 1), ("海南岛", 109.8, 19.2, 1.35, 5, 2),
        ("日本群岛", 138.0, 36.5, 1.0, 5, 1), ("菲律宾群岛", 122.0, 12.0, 1.3, 5, 2),
        ("马来群岛", 118.0, 0.0, 1.4, 5, 2), ("印度尼西亚群岛", 120.0, -2.0, 1.6, 5, 2),
        ("斯里兰卡岛", 80.7, 7.5, 1.6, 5, 2), ("中南半岛", 103.0, 15.0, 1.25, 5, 1),
        ("印度半岛", 78.0, 20.0, 1.25, 5, 1), ("阿拉伯半岛", 45.0, 24.0, 1.0, 5, 1),
        ("朝鲜半岛", 127.0, 38.0, 1.7, 5, 2), ("堪察加半岛", 160.0, 56.0, 2.0, 5, 2),
        ("巴尔干半岛", 22.0, 41.0, 2.2, 5, 2), ("小亚细亚半岛", 33.0, 39.0, 2.1, 5, 2),
        ("西奈半岛", 33.5, 29.5, 2.4, 5, 3), ("马达加斯加岛", 47.0, -19.0, 1.4, 5, 2),
        ("格陵兰岛", -42.0, 72.0, 1.0, 5, 1), ("新几内亚岛", 140.0, -5.0, 1.6, 5, 2),
        ("加里曼丹岛", 114.0, 1.0, 1.8, 5, 2), ("苏门答腊岛", 101.0, -1.0, 1.8, 5, 2),
        ("爪哇岛", 110.0, -7.5, 1.9, 5, 3), ("大不列颠岛", -2.0, 54.0, 1.5, 5, 2),
        ("冰岛", -19.0, 65.0, 1.7, 5, 2), ("新西兰北岛", 176.0, -38.0, 2.0, 5, 3),
        ("新西兰南岛", 170.0, -43.0, 2.0, 5, 3), ("火地岛", -68.0, -54.0, 2.2, 5, 3),
        ("安第斯山脉", -70.0, -20.0, 1.0, 5, 1), ("落基山脉", -112.0, 45.0, 1.0, 5, 1),
        ("亚马孙平原", -60.0, -3.0, 1.2, 5, 1), ("巴西高原", -48.0, -12.0, 1.3, 5, 2),
        ("撒哈拉沙漠", 10.0, 23.0, 1.0, 5, 1), ("刚果盆地", 22.0, -1.0, 1.2, 5, 1),
        ("东非高原", 36.0, 0.0, 1.4, 5, 2), ("南非高原", 25.0, -25.0, 1.6, 5, 2),
        ("埃塞俄比亚高原", 39.0, 9.0, 1.6, 5, 2), ("阿尔卑斯山脉", 10.0, 46.5, 1.0, 5, 1),
        ("大分水岭", 147.0, -25.0, 1.2, 5, 1), ("澳大利亚大盆地", 140.0, -25.0, 2.0, 5, 3),
        ("东欧平原", 40.0, 55.0, 1.3, 5, 2), ("西西伯利亚平原", 75.0, 60.0, 1.2, 5, 1),
        ("中西伯利亚高原", 105.0, 65.0, 1.3, 5, 2), ("东西伯利亚山地", 150.0, 65.0, 1.4, 5, 2),
        ("乌拉尔山脉", 60.0, 60.0, 1.0, 5, 1), ("伊朗高原", 55.0, 33.0, 1.3, 5, 2),
        ("德干高原", 78.0, 18.0, 1.3, 5, 2),
        ("长江", 112.5, 30.5, 1.55, 6, 1), ("黄河", 107.0, 36.5, 1.55, 6, 1),
        ("长山山脉", 106.0, 17.5, 2.0, 5, 2), ("红河", 105.5, 21.5, 2.0, 6, 2),
        ("湄公河", 105.5, 13.5, 2.0, 6, 2), ("伊洛瓦底江", 96.0, 19.0, 2.4, 6, 2),
        ("萨尔温江", 98.0, 19.0, 2.6, 6, 3), ("若开山脉", 94.0, 20.0, 2.8, 5, 3),
        ("他念他翁山", 99.0, 16.0, 3.0, 5, 3), ("马来半岛", 102.0, 5.0, 2.0, 5, 2),
        ("澜沧江-湄公河", 100.5, 21.0, 2.2, 6, 2), ("雅鲁藏布江", 88.0, 29.5, 2.2, 6, 2),
        ("黑龙江", 127.0, 48.0, 2.2, 6, 2), ("珠江水系", 111.0, 23.0, 2.6, 6, 3),
        ("贝加尔湖", 108.0, 53.5, 1.4, 6, 1), ("巴尔喀什湖", 75.0, 46.5, 1.7, 6, 2),
        ("青海湖", 100.2, 36.9, 1.8, 6, 2), ("鄱阳湖", 116.2, 29.1, 2.2, 6, 3),
        ("洞庭湖", 112.9, 29.2, 2.2, 6, 3), ("太湖", 120.2, 31.2, 2.3, 6, 3),
        ("里海", 51.0, 42.0, 1.05, 6, 1), ("咸海", 59.5, 45.0, 2.0, 6, 3),
        ("太平洋", 160.0, 20.0, 1.0, 6, 1), ("印度洋", 80.0, -15.0, 1.0, 6, 1),
        ("北冰洋", 0.0, 85.0, 1.0, 6, 1), ("大西洋", -40.0, 20.0, 1.0, 6, 1),
    ]
    # Normalize manual feature names to avoid half-width characters and duplicate weird names.
    manual = [(name, x, y, z, k, t) for name, x, y, z, k, t in manual]
    for name, x, y, z, k, t in manual:
        if ("L", name) in seen or ("W", name) in seen or ("R", name) in seen or ("K", name) in seen:
            continue
        out.append({"zh": name, "x": x, "y": y, "z": z, "m": 60.0, "k": k, "t": t, "p": 0})
    # Standard textbook names and a few labels that should appear on the
    # opening globe. Rename island-group synonyms, then deduplicate by name.
    rename = {
        "印度次大陆": "印度半岛", "日本": "日本群岛", "菲律宾": "菲律宾群岛",
        "印度尼西亚": "印度尼西亚群岛", "澳大利亚": "澳大利亚大陆",
        "澳大利亚洲": "澳大利亚大陆", "印度支那半岛": "中南半岛",
        "陆地东南亚": "中南半岛", "大巽他群岛": "马来群岛",
        "安南山脉": "长山山脉", "安第斯山脉": "安第斯山脉",
        "洛矶山脉": "落基山脉", "阿尔卑斯山": "阿尔卑斯山脉",
        "新几内亚": "新几内亚岛", "加里曼丹": "加里曼丹岛",
        "苏门答腊": "苏门答腊岛", "爪哇": "爪哇岛", "大不列颠": "大不列颠岛",
    }
    keyz = {
        "青藏高原": 0.93, "亚洲": 0.94, "喜马拉雅山脉": 0.94,
        "天山山脉": 0.95, "昆仑山脉": 0.95, "华北平原": 0.95,
        "东北平原": 0.95, "德干高原": 0.95, "阿拉伯半岛": 0.95,
        "印度半岛": 0.95, "日本群岛": 0.95, "台湾岛": 0.95,
        "海南岛": 0.95, "太平洋": 0.95, "印度洋": 0.95, "北冰洋": 0.95,
        "欧洲": 0.95, "非洲": 0.95, "北美洲": 0.95, "南美洲": 0.95,
    }
    for x in out:
        if x["k"] >= 5:
            x["zh"] = rename.get(x["zh"], x["zh"])
            if x["zh"] in keyz:
                x["z"] = min(x["z"], keyz[x["zh"]])
    # Sort physical labels by priority (t ascending), preserving existing admin label order.
    admin = [x for x in out if x["k"] < 5]
    physical = [x for x in out if x["k"] >= 5]
    physical.sort(key=lambda x: (x["t"], x["z"], x["zh"]))
    dedup = {}
    for x in physical:
        if x["zh"] in dedup:
            continue
        dedup[x["zh"]] = x
    physical = list(dedup.values())
    print("total", len(admin), "+", len(physical), "=", len(admin) + len(physical))
    (A / "labels.json").write_text(json.dumps(admin + physical, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("wrote", A / "labels.json", round((A / "labels.json").stat().st_size / 1024 / 1024, 2), "MiB")

if __name__ == "__main__":
    main()
