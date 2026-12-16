#!/usr/bin/env python3
"""Build the 世界气候类型分布图 texture and the thematic basemap.

Source: Köppen-Geiger 1991-2020 (Beck et al. 2023) served by the Oregon
Explorer ArcGIS MapServer, exported to an equirectangular 4096x2048 PNG.
Classes are merged into the common Chinese textbook climate types.
"""
import json, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
A = ROOT / "assets"
D = ROOT / "data-src"
W, H = 4096, 2048

# Chinese textbook climate types, in legend order.
TYPES = [
    ("热带雨林气候", (47, 145, 91)),
    ("热带草原气候", (177, 207, 114)),
    ("热带季风气候", (213, 205, 102)),
    ("热带沙漠气候", (238, 188, 94)),
    ("亚热带季风和湿润气候", (161, 208, 132)),
    ("地中海气候", (213, 177, 105)),
    ("温带海洋性气候", (119, 192, 171)),
    ("温带季风气候", (197, 214, 139)),
    ("温带大陆性气候", (226, 205, 165)),
    ("亚寒带针叶林气候", (73, 150, 138)),
    ("苔原气候", (178, 193, 188)),
    ("冰原气候", (241, 247, 250)),
    ("高原山地气候", (182, 165, 150)),
]
OCEAN = (216, 234, 246)

# Köppen class -> index into TYPES.
# Af/Am/Aw=rainforest/monsoon/savanna; BWh/BSh=hot desert/savanna;
# BWk/BSk=cold arid -> continental; Cs=Mediterranean; Cw/Cfa=subtropical;
# Cfb/Cfc=marine west coast; Dwa/Dwb=temperate monsoon; Dfa/Dfb/Ds*=continental;
# Dfc/Dfd/Dwc/Dwd=subarctic; ET=tundra; EF=ice cap.
K2T = {
    "Af": 0, "Am": 2, "Aw": 1, "As": 1,
    "BWh": 3, "BWk": 8, "BSh": 1, "BSk": 8,
    "Csa": 5, "Csb": 5, "Csc": 5,
    "Cwa": 4, "Cwb": 4, "Cwc": 6,
    "Cfa": 4, "Cfb": 6, "Cfc": 6,
    "Dsa": 8, "Dsb": 8, "Dsc": 9, "Dsd": 9,
    "Dwa": 7, "Dwb": 7, "Dwc": 9, "Dwd": 9,
    "Dfa": 8, "Dfb": 8, "Dfc": 9, "Dfd": 9,
    "ET": 10, "EF": 11,
}

def main():
    legend = json.loads((D / "kg_legend.json").read_text())
    codes = [x["code"] for x in legend]
    palette = np.array([tuple(x["rgb"]) for x in legend], dtype=np.uint8)
    src = np.asarray(Image.open(D / "kg_4096.png").convert("RGBA"))
    assert src.shape[:2] == (H, W), src.shape
    rgb = src[..., :3].astype(np.int16)
    alpha = src[..., 3] > 127
    # Map each pixel to its exact legend colour (or nearest if antialiased).
    flat = rgb.reshape(-1, 3)
    pal = palette.astype(np.int16)
    # exact lookup first
    lookup = {tuple(int(v) for v in pal[i]): i for i in range(len(pal))}
    idx = np.full(flat.shape[0], -1, dtype=np.int16)
    for i, c in enumerate(pal):
        m = np.all(flat == c, axis=1)
        if m.any():
            idx[m] = i
    unknown = (idx < 0) & (alpha.reshape(-1))
    if unknown.any():
        # nearest colour for any antialiased pixels
        u = flat[unknown]
        d2 = ((u[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
        idx[unknown] = d2.argmin(axis=1)
    idx = idx.reshape(H, W)
    # map code index -> Chinese type
    ko_to_type = np.array([K2T[c] for c in codes], dtype=np.int16)
    type_grid = np.full((H, W), -1, dtype=np.int16)
    land = alpha
    type_grid[land] = ko_to_type[idx[land]]

    # South/SE Asia is mapped to tropical monsoon in Chinese textbook maps even
    # where Köppen has Aw/Cwa/Cwb (seasonal dry winter). Apply a regional
    # override so the colours agree with the classic "印度半岛/中南半岛" reading.
    lon = np.linspace(-180, 180, W, endpoint=False)[None, :] + 180.0 / W
    lat2 = np.linspace(90, -90, H, endpoint=False)[:, None] + 90.0 / H
    monsoon_region = (((lon >= 65) & (lon <= 105) & (lat2 >= -10) & (lat2 <= 25)) |
                      ((lon >= 107) & (lon <= 113) & (lat2 >= 17) & (lat2 <= 23)))
    for code in ("Aw", "Cwa", "Cwb"):
        ci = codes.index(code)
        type_grid[(idx == ci) & land & monsoon_region] = 2

    # Highland climate: rugged/high land above 3000 m, excluding polar ice sheets.
    dem = np.load(D / "dem_global_8k.npy")  # 4096x8192, north-up
    dem = dem.reshape(H, 2, W, 2).max(axis=(1, 3))
    lat = np.linspace(90, -90, H, endpoint=False)[:, None] + 90.0 / H
    highland = (dem > 3000.0) & land & (np.abs(lat) < 60.0)
    type_grid[highland] = 12
    print("land", land.mean().round(3), "highland of land", (highland.sum() / max(1, land.sum())).round(3))

    # Compose the climate texture.
    out = np.empty((H, W, 3), dtype=np.uint8)
    out[:] = OCEAN
    for i, (name, col) in enumerate(TYPES):
        out[type_grid == i] = col
    climate = Image.fromarray(out, "RGB")
    climate.save(A / "climate-4k.webp", quality=92, method=6)
    print("wrote", A / "climate-4k.webp", (A / "climate-4k.webp").stat().st_size / 1024 / 1024, "MiB")

    # Thematic basemap for ocean currents (ocean + pale land; coast/borders are vector).
    base = np.empty((H, W, 3), dtype=np.uint8)
    base[:] = OCEAN
    base[land] = (246, 242, 228)
    Image.fromarray(base, "RGB").resize((W // 2, H // 2), Image.Resampling.LANCZOS).save(
        A / "thematic-base-2k.webp", quality=92, method=6)
    print("wrote", A / "thematic-base-2k.webp")

    # Legend JSON used by the page (same order as TYPES).
    legend_json = [{"name": n, "color": "#%02x%02x%02x" % c} for n, c in TYPES]
    (A / "climate-legend.json").write_text(json.dumps(legend_json, ensure_ascii=False))
    print("wrote", A / "climate-legend.json")

if __name__ == "__main__":
    main()
