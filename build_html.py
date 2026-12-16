#!/usr/bin/env python3
"""Build the self-contained globe preview page (textures and vector data inlined)."""
import base64, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT / "app" / "index.template.html"
TEXTURE = ROOT / "assets" / "terrain-global-8k.webp"
DETAIL_TEXTURE = ROOT / "assets" / "terrain-asia-8k.webp"
ADMIN_TEXTURE = ROOT / "assets" / "admin-base-4k.webp"
ADMIN_MASK = ROOT / "assets" / "admin-landmask-8k.png"
LABELS = ROOT / "assets" / "labels.json"
TERRAIN_WATER = ROOT / "assets" / "terrain-water.json"
BORDERS = ROOT / "assets" / "borders-50m.json"
STANDARD_OUTLINES = ROOT / "assets" / "standard-outlines.json"
NINE_DASH = ROOT / "assets" / "nine-dash.json"
FOREIGN_ADMIN1 = ROOT / "assets" / "foreign-admin1.json"
CHINA_LINES = ROOT / "assets" / "china-admin-lines.json"
TERRAIN_CONTOURS = ROOT / "assets" / "terrain-contours.json"
CLIMATE_TEXTURE = ROOT / "assets" / "climate-4k.webp"
THEME_BASE_TEXTURE = ROOT / "assets" / "thematic-base-2k.webp"
CLIMATE_LEGEND = ROOT / "assets" / "climate-legend.json"
THEMATIC_LABELS = ROOT / "assets" / "thematic-labels.json"
CURRENTS = ROOT / "assets" / "currents.json"
OUT = ROOT / "dist" / "index.html"

PLACEHOLDERS = {
    "__EARTH_TEXTURE_DATA_URI__": None,
    "__ASIA_TEXTURE_DATA_URI__": None,
    "__ADMIN_TEXTURE_DATA_URI__": None,
    "__ADMIN_MASK_DATA_URI__": None,
    "__COUNTRY_LABELS_JSON__": None,
    "__TERRAIN_WATER_JSON__": None,
    "__BORDER_LINES_JSON__": None,
    "__STANDARD_OUTLINES_JSON__": None,
    "__NINE_DASH_JSON__": None,
    "__FOREIGN_ADMIN1_JSON__": None,
    "__CHINA_ADMIN_LINES_JSON__": None,
    "__TERRAIN_CONTOURS_JSON__": None,
    "__CLIMATE_TEXTURE_DATA_URI__": None,
    "__THEME_BASE_TEXTURE_DATA_URI__": None,
    "__CLIMATE_LEGEND_JSON__": None,
    "__THEMATIC_LABELS_JSON__": None,
    "__CURRENTS_JSON__": None,
}

def main():
    html = TEMPLATE.read_text(encoding="utf-8")
    textures = {
        "__EARTH_TEXTURE_DATA_URI__": ("data:image/webp;base64,", TEXTURE),
        "__ASIA_TEXTURE_DATA_URI__": ("data:image/webp;base64,", DETAIL_TEXTURE),
        "__ADMIN_TEXTURE_DATA_URI__": ("data:image/webp;base64,", ADMIN_TEXTURE),
        "__ADMIN_MASK_DATA_URI__": ("data:image/png;base64,", ADMIN_MASK),
        "__CLIMATE_TEXTURE_DATA_URI__": ("data:image/webp;base64,", CLIMATE_TEXTURE),
        "__THEME_BASE_TEXTURE_DATA_URI__": ("data:image/webp;base64,", THEME_BASE_TEXTURE),
    }
    jsons = {
        "__COUNTRY_LABELS_JSON__": LABELS,
        "__TERRAIN_WATER_JSON__": TERRAIN_WATER,
        "__BORDER_LINES_JSON__": BORDERS,
        "__STANDARD_OUTLINES_JSON__": STANDARD_OUTLINES,
        "__NINE_DASH_JSON__": NINE_DASH,
        "__FOREIGN_ADMIN1_JSON__": FOREIGN_ADMIN1,
        "__CHINA_ADMIN_LINES_JSON__": CHINA_LINES,
        "__TERRAIN_CONTOURS_JSON__": TERRAIN_CONTOURS,
        "__CLIMATE_LEGEND_JSON__": CLIMATE_LEGEND,
        "__THEMATIC_LABELS_JSON__": THEMATIC_LABELS,
        "__CURRENTS_JSON__": CURRENTS,
    }
    for placeholder in PLACEHOLDERS:
        if html.count(placeholder) != 1:
            raise SystemExit(f"template placeholder missing or duplicated: {placeholder}")
    for placeholder, (prefix, path) in textures.items():
        html = html.replace(placeholder, prefix + base64.b64encode(path.read_bytes()).decode("ascii"))
    for placeholder, path in jsons.items():
        text = path.read_text(encoding="utf-8").strip()
        json.loads(text)
        html = html.replace(placeholder, text)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size/1024/1024:.2f} MiB)")

if __name__ == "__main__":
    main()
