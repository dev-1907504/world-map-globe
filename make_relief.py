#!/usr/bin/env python3
"""Build an 8K East Asia hillshade from Mapzen terrain tiles (z7) to sharpen
mountain relief in terrain mode. Output: assets/asia-relief-8k.webp (L)."""
import math
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
TILES = ROOT / "data-src" / "terrarium7" / "7"
OUT = ROOT / "assets" / "asia-relief-8k.webp"
Z = 7
X0, X1 = 78, 120
Y0, Y1 = 37, 63
# The terrain detail region is lon 40..160, lat 0..60.
LON0, LON1, LAT0, LAT1 = 40.0, 160.0, 0.0, 60.0
W, H = 8192, 4096
TILE = 256


def merc_y(lat):
    return (1.0 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2.0


def read_mosaic():
    mw = (X1 - X0 + 1) * TILE
    mh = (Y1 - Y0 + 1) * TILE
    elev = np.zeros((mh, mw), dtype=np.float32)
    missing = []
    for y in range(Y0, Y1 + 1):
        for x in range(X0, X1 + 1):
            p = TILES / str(x) / f"{y}.png"
            if not p.exists():
                missing.append((x, y))
                continue
            rgb = np.asarray(Image.open(p).convert("RGB"), dtype=np.float32)
            e = rgb[..., 0] * 256.0 + rgb[..., 1] + rgb[..., 2] / 256.0 - 32768.0
            oy = (y - Y0) * TILE
            ox = (x - X0) * TILE
            elev[oy:oy + TILE, ox:ox + TILE] = e
    print("mosaic", mw, "x", mh, "missing tiles", len(missing))
    if missing:
        print("missing examples", missing[:8])
    return elev


def bilinear(src, sx, sy):
    """sx: array width, sy: array height; returns src sampled at those pixel coords."""
    h, w = src.shape
    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    fx = (sx - x0).astype(np.float32)
    fy = (sy - y0).astype(np.float32)
    x0c = np.clip(x0, 0, w - 1); x1c = np.clip(x0 + 1, 0, w - 1)
    y0c = np.clip(y0, 0, h - 1); y1c = np.clip(y0 + 1, 0, h - 1)
    a = src[y0c][:, x0c] * (1 - fx)[None, :] + src[y0c][:, x1c] * fx[None, :]
    b = src[y1c][:, x0c] * (1 - fx)[None, :] + src[y1c][:, x1c] * fx[None, :]
    return a * (1 - fy)[:, None] + b * fy[:, None]


def main():
    mosaic = read_mosaic()
    lons = LON0 + (np.arange(W, dtype=np.float32) + 0.5) / W * (LON1 - LON0)
    sx = ((lons + 180.0) / 360.0 * (2 ** Z) - X0) * TILE
    lat_centers = LAT1 - (np.arange(H, dtype=np.float64) + 0.5) / H * (LAT1 - LAT0)
    dx_full = np.radians((LON1 - LON0) / W) * 111320.0 * np.cos(np.radians(lat_centers))
    dy = np.radians((LAT1 - LAT0) / H) * 111320.0
    lx, ly, lz = -0.48, 0.56, 0.675
    llen = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx /= llen; ly /= llen; lz /= llen

    def sample_rows(rows):
        lats = LAT1 - (rows.astype(np.float32) + 0.5) / H * (LAT1 - LAT0)
        sy = (merc_y(lats) * (2 ** Z) - Y0) * TILE
        return bilinear(mosaic, sx, sy)

    out = np.empty((H, W), dtype=np.uint8)
    rows_per_chunk = 512
    for r0 in range(0, H, rows_per_chunk):
        r1 = min(H, r0 + rows_per_chunk)
        # elevation rows r0-1 .. r1 (clamped/duplicated at the global edges)
        need = np.arange(r0 - 1, r1 + 1)
        need = np.clip(need, 0, H - 1)
        # ensure edge duplicates so that len(z)==(r1-r0)+2
        z = sample_rows(need.astype(np.float32))
        # 'need' already duplicates the first/last global row via np.clip, so
        # z always provides the one-row halo needed by the central differences.
        zc = z[1:-1]
        zp = np.pad(zc, ((0, 0), (1, 1)), mode="edge")
        dx = dx_full[r0:r1][:, None]
        dzdx = (zp[:, 2:] - zp[:, :-2]) / (2.0 * dx)
        dzdy = -(z[2:] - z[:-2]) / (2.0 * dy)
        nx = -dzdx
        ny = -dzdy
        inv = 1.0 / np.sqrt(nx * nx + ny * ny + 1.0)
        nx *= inv; ny *= inv
        shade = np.clip(nx * lx + ny * ly + inv * lz, 0.0, 1.0)
        shade[zc <= 0.5] = 0.5
        shade = np.clip(0.5 + (shade - 0.5) * 1.35, 0.0, 1.0)
        out[r0:r1] = np.uint8(shade * 255.0 + 0.5)
        if r0 % (rows_per_chunk * 4) == 0:
            print("rows", r0, "/", H, flush=True)
    del mosaic
    img = Image.fromarray(out, mode="L")
    img.save(OUT, "WEBP", quality=80, method=6)
    print("wrote", OUT, round(OUT.stat().st_size / 1024 / 1024, 2), "MiB", flush=True)


if __name__ == "__main__":
    main()
