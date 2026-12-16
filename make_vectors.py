#!/usr/bin/env python3
"""Prepare vector data for the preview overlay from Natural Earth (public domain)."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data-src"
OUT = ROOT / "assets"

SHORT_NAMES = {
    "中华人民共和国": "中国",
    "大韩民国": "韩国",
    "朝鲜民主主义人民共和国": "朝鲜",
    "蒙古国": "蒙古",
    "阿拉伯联合酋长国": "阿联酋",
    "波斯尼亚和黑塞哥维那": "波黑",
    "中非共和国": "中非",
}
LABEL_ALLOWED_TYPES = {"Sovereign country", "Country", "Sovereignty"}
LABEL_BLOCKED = {"TWN", "ATA", "HKG", "MAC", "GRL"}
MIN_ZOOM = {2: 1.0, 3: 1.32, 4: 1.7}


def pack_lines(path, only_type=None):
    data = json.loads(path.read_text(encoding="utf-8"))
    lines = []
    for feature in data["features"]:
        if only_type and feature["properties"].get("TYPE") != only_type:
            continue
        geom = feature["geometry"]
        parts = [geom["coordinates"]] if geom["type"] == "LineString" else geom["coordinates"]
        for part in parts:
            flat = []
            for lon, lat in part:
                flat.extend((round(lon, 3), round(lat, 3)))
            if len(flat) >= 4:
                lines.append(flat)
    return lines


def build_labels():
    data = json.loads((SRC / "ne_10m_admin_0_countries.geojson").read_text(encoding="utf-8"))
    labels = []
    for feature in data["features"]:
        p = feature["properties"]
        rank = p["LABELRANK"]
        if rank not in MIN_ZOOM or p["TYPE"] not in LABEL_ALLOWED_TYPES:
            continue
        if p["ISO_A3"] in LABEL_BLOCKED or p["ADM0_A3"] in LABEL_BLOCKED:
            continue
        name = SHORT_NAMES.get(p["NAME_ZH"], p["NAME_ZH"])
        labels.append({
            "zh": name,
            "x": round(p["LABEL_X"], 2),
            "y": round(p["LABEL_Y"], 2),
            "r": rank,
            "z": MIN_ZOOM[rank],
            "p": int(p.get("POP_EST") or 0),
        })
    labels.sort(key=lambda d: (d["r"], -d["p"]))
    return labels


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    borders = pack_lines(SRC / "ne_50m_admin_0_boundary_lines_land.geojson")
    (OUT / "borders-50m.json").write_text(json.dumps(borders, separators=(",", ":")), encoding="utf-8")
    labels = build_labels()
    (OUT / "country-labels.json").write_text(json.dumps(labels, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("borders:", len(borders), "lines,", sum(len(l) // 2 for l in borders), "points")
    print("labels:", len(labels), "tiers:", {k: sum(1 for x in labels if x["r"] == k) for k in MIN_ZOOM})


if __name__ == "__main__":
    main()
