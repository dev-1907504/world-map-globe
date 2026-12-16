#!/usr/bin/env python3
"""Build layered-hypsometric terrain textures with multi-directional hillshade.

Global 8K base and East Asia 8K detail use the same hypsometric palette.
Ocean/lake colours come from the Natural Earth II texture; land elevation is
from Mapzen Terrarium z5 (global) / z7 (East Asia). Multi-directional hillshade
uses four light azimuths.
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data-src"
ASSETS = ROOT / "assets"
R_EARTH = 6371000.0

# elevation thresholds (m) and band colours
THRESH = np.array([0, 200, 500, 1000, 1500, 2000, 3000, 4000, 5000, 6000], dtype=np.float32)
BANDS = np.array([
    (112, 172, 86), (150, 190, 96), (192, 200, 112), (226, 190, 114),
    (214, 164, 100), (194, 138, 87), (160, 106, 68), (134, 86, 58),
    (176, 136, 115), (214, 198, 184), (248, 246, 242),
], dtype=np.float32) / 255.0


def rasterize_lakes(lon0, lon1, lat0, lat1, W, H):
    shp = shapefile_reader()
    scale = 2
    img = Image.new("L", (W * scale, H * scale), 0)
    draw = ImageDraw.Draw(img)
    for sh in shp.iterShapes():
        parts = list(sh.parts) + [len(sh.points)]
        for a, b in zip(parts, parts[1:]):
            # Draw the whole polygon; PIL clips it to the target canvas so
            # polygons crossing the regional window edge are represented correctly.
            pts = [((lon - lon0) / (lon1 - lon0) * W * scale,
                    (lat1 - lat) / (lat1 - lat0) * H * scale) for lon, lat in sh.points[a:b]]
            if len(pts) >= 3:
                draw.polygon(pts, fill=255)
    img = img.resize((W, H), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32) / 255.0


def shapefile_reader():
    import shapefile
    return shapefile.Reader(str(SRC / "lakes10" / "ne_10m_lakes.shp"))


def hillshade_multidir(dem, lat0, lat1, lon0, lon1):
    H, W = dem.shape
    lat = lat1 - (np.arange(H, dtype=np.float64) + 0.5) / H * (lat1 - lat0)
    dx = np.radians((lon1 - lon0) / W) * R_EARTH * np.cos(np.radians(lat))
    dy = np.radians((lat1 - lat0) / H) * R_EARTH
    z = np.pad(dem.astype(np.float64), ((1, 1), (1, 1)), mode="edge")
    dzdx = (z[1:-1, 2:] - z[1:-1, :-2]) / (2.0 * dx[:, None])
    dzdy = -(z[2:, 1:-1] - z[:-2, 1:-1]) / (2.0 * dy)
    nx = -dzdx; ny = -dzdy; nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + 1.0)
    nx *= inv; ny *= inv; nz *= inv
    shade = np.zeros_like(nx)
    for az in (315.0, 45.0, 135.0, 225.0):
        alt = math.radians(45.0)
        a = math.radians(az)
        L = (math.sin(a) * math.cos(alt), math.cos(a) * math.cos(alt), math.sin(alt))
        shade += np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0.0, 1.0)
    shade *= 0.25
    shade = np.clip(0.5 + (shade - 0.5) * 1.45, 0.0, 1.0)
    return shade


def build(name, dem_path, mask_path, old_texture_path, lat0, lat1, lon0, lon1, lake_mask, out_path, quality=82):
    dem = np.load(dem_path)
    mask = np.asarray(Image.open(mask_path).convert("L"), dtype=np.float32) / 255.0
    old = np.asarray(Image.open(old_texture_path).convert("RGB"), dtype=np.float32) / 255.0
    if dem.shape != mask.shape:
        raise SystemExit(f"shape mismatch {name}: {dem.shape} vs {mask.shape}")
    idx = np.digitize(dem, THRESH, right=True)
    hyps = BANDS[idx]
    # Gently retain some natural land colour, then shade with multidirectional hillshade.
    nat = old
    land_col = hyps * 0.88 + nat * 0.12
    shade = hillshade_multidir(dem, lat0, lat1, lon0, lon1)
    factor = (0.70 + 0.52 * shade)[..., None]
    land_col = land_col * factor
    # Keep the Natural Earth snow/ice sheets (Greenland, Antarctica, ice caps):
    # the coarse global DEM does not represent ice-surface elevation reliably.
    ice = (old.mean(axis=-1) > 0.80) & (old.min(axis=-1) > 0.70) & (mask > 0.5)
    land_col = np.where(ice[..., None], old, land_col)
    ocean = nat
    water = np.maximum((1.0 - mask), lake_mask)
    water = np.clip(water, 0.0, 1.0)
    # keep ocean/lake colours from Natural Earth; land gets the hypsometric map
    col = ocean * water[..., None] + land_col * (1.0 - water[..., None])
    out = Image.fromarray(np.uint8(np.clip(col, 0, 1) * 255.0 + 0.5), mode="RGB")
    out.save(out_path, "WEBP", quality=quality, method=6)
    print("wrote", out_path, round(out_path.stat().st_size / 1024 / 1024, 2), "MiB", flush=True)


def main():
    # global lakes in a global raster; Asia lakes in the regional crop
    lake_global = rasterize_lakes(-180, 180, -90, 90, 8192, 4096)
    np.save(SRC / "lake_mask_global_8k.npy", lake_global.astype(np.float32))
    lake_asia = rasterize_lakes(40, 160, 0, 60, 8192, 4096)
    np.save(SRC / "lake_mask_asia_8k.npy", lake_asia.astype(np.float32))
    build("global", SRC / "dem_global_8k.npy", ASSETS / "earth-landmask-8k.png",
          ASSETS / "earth-globe-8k.webp", -90, 90, -180, 180, lake_global,
          ASSETS / "terrain-global-8k.webp")
    build("asia", SRC / "dem_asia_8k.npy", ASSETS / "asia-landmask-8k.png",
          ASSETS / "earth-asia-8k.webp", 0, 60, 40, 160, lake_asia,
          ASSETS / "terrain-asia-8k.webp")


if __name__ == "__main__":
    main()
