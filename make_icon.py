#!/usr/bin/env python3
"""Generate a minimal globe app icon from the Natural Earth land mask."""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
A = ROOT / "assets"
OUT = ROOT / "dist"
S = 1024
R = 330.0
CX = CY = S / 2

def orthographic_land():
    mask = np.asarray(Image.open(A / "earth-landmask-8k.png").convert("L"), dtype=np.float32) / 255.0
    H, W = mask.shape
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    X = (xx - CX) / R
    Y = -(yy - CY) / R
    r2 = X * X + Y * Y
    inside = r2 <= 1.0
    Z = np.sqrt(np.clip(1.0 - r2, 0.0, 1.0))
    lat0 = math.radians(20.0)
    lon0 = math.radians(105.0)
    lat = np.arcsin(np.clip(Y * math.cos(lat0) + Z * math.sin(lat0), -1, 1))
    lon = lon0 + np.arctan2(X, Z * math.cos(lat0) - Y * math.sin(lat0))
    # normalize longitude
    lon = (lon + math.pi) % (2 * math.pi) - math.pi
    ix = np.clip(((lon + math.pi) / (2 * math.pi) * W).astype(np.int32) % W, 0, W - 1)
    iy = np.clip(((math.pi / 2 - lat) / math.pi * H).astype(np.int32), 0, H - 1)
    land = mask[iy, ix] > 0.5
    land &= inside
    return X, Y, Z, land, inside, lat

def build(dark=True):
    X, Y, Z, land, inside, lat = orthographic_land()
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    # background gradient + rounded square
    if dark:
        top = np.array([13, 40, 63], dtype=np.float32)
        bot = np.array([10, 61, 92], dtype=np.float32)
    else:
        top = np.array([250, 253, 255], dtype=np.float32)
        bot = np.array([223, 239, 250], dtype=np.float32)
    t = np.clip(yy / S, 0, 1)[..., None]
    bg = top * (1 - t) + bot * t
    img = Image.fromarray(np.uint8(bg), "RGB").convert("RGBA")
    # soft glow behind the globe
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((CX - R - 24, CY - R - 24, CX + R + 24, CY + R + 24),
               fill=(255, 255, 255, 20 if dark else 70))
    glow = glow.filter(ImageFilter.GaussianBlur(26))
    img.alpha_composite(glow)
    # shadow
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((CX - R - 18, CY - R + 22, CX + R + 18, CY + R + 46), fill=(0, 0, 0, 130))
    shadow = shadow.filter(ImageFilter.GaussianBlur(28))
    img.alpha_composite(shadow)

    # ocean/land shading from a soft top-left light
    lx, ly, lz = -0.38, 0.42, 0.82
    n = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / n, ly / n, lz / n
    # view-space normal is (X, Y, Z); screen Y is down so light Y is +0.42 (from lower-left visually?)
    diff = np.clip(X * lx + Y * ly + Z * lz, 0, 1)
    ocean_near = np.array([51, 149, 198], dtype=np.float32)
    ocean_far = np.array([11, 65, 99], dtype=np.float32)
    oc = ocean_near[None, None, :] * (0.34 + 0.48 * diff[..., None]) + ocean_far[None, None, :] * (0.66 - 0.48 * diff[..., None])
    land_near = np.array([158, 224, 172], dtype=np.float32)
    land_far = np.array([86, 166, 123], dtype=np.float32)
    lc = land_near[None, None, :] * (0.45 + 0.55 * diff[..., None]) + land_far[None, None, :] * (0.55 - 0.55 * diff[..., None])
    # ice caps / high latitude land softly white
    ice = np.clip((np.abs(lat) - math.radians(62)) / math.radians(16), 0, 1)[..., None]
    lc = lc * (1 - 0.85 * ice) + np.array([239, 248, 255], dtype=np.float32)[None, None, :] * (0.85 * ice)
    col = np.where(land[..., None], lc, oc)
    # darken at the limb for a bit of sphere depth
    limb = np.clip((1.0 - Z) ** 1.5 * 0.55, 0, 0.55)[..., None]
    col = col * (1 - limb) + np.array([6, 26, 42], dtype=np.float32)[None, None, :] * limb
    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., :3] = np.uint8(np.clip(col, 0, 255))
    rgba[..., 3] = np.where(inside, 255, 0)
    globe = Image.fromarray(rgba, "RGBA")
    img.alpha_composite(globe)

    # graticule, clipped to the globe circle
    grat = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grat)
    lat0 = math.radians(20.0); lon0 = math.radians(105.0)
    def proj(lat, lon):
        la = math.radians(lat); lo = math.radians(lon)
        cosc = math.sin(lat0) * math.sin(la) + math.cos(lat0) * math.cos(la) * math.cos(lo - lon0)
        if cosc < 0:
            return None
        x = math.cos(la) * math.sin(lo - lon0)
        y = math.cos(lat0) * math.sin(la) - math.sin(lat0) * math.cos(la) * math.cos(lo - lon0)
        return (CX + R * x, CY - R * y)
    def line(pts, alpha, width=4):
        seg = []
        for p in pts:
            if p is None:
                if len(seg) > 1:
                    gd.line(seg, fill=(255, 255, 255, alpha), width=width, joint="curve")
                seg = []
            else:
                seg.append(p)
        if len(seg) > 1:
            gd.line(seg, fill=(255, 255, 255, alpha), width=width, joint="curve")
    # meridians and parallels
    for lon in range(-180, 180, 30):
        line([proj(lat, lon) for lat in range(-90, 91, 2)], 58, 3)
    for lat in range(-60, 61, 30):
        line([proj(lat, lon) for lon in range(-180, 181, 2)], 58, 3)
    # equator / central meridian slightly stronger
    line([proj(0, lon) for lon in range(-180, 181, 2)], 95, 4)
    line([proj(lat, 105) for lat in range(-90, 91, 2)], 80, 4)
    # clip graticule to the disc
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse((CX - R, CY - R, CX + R, CY + R), fill=255)
    grat.putalpha(Image.composite(grat.getchannel("A"), Image.new("L", (S, S), 0), mask))
    img.alpha_composite(grat)

    # crisp white rim
    rim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.ellipse((CX - R, CY - R, CX + R, CY + R), outline=(250, 253, 255, 240), width=16)
    img.alpha_composite(rim)

    # rounded-square mask (transparent corners)
    rmask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(rmask).rounded_rectangle((0, 0, S - 1, S - 1), radius=216, fill=255)
    img.putalpha(rmask)
    # very subtle inner border for light backgrounds
    border = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(border)
    bd.rounded_rectangle((5, 5, S - 6, S - 6), radius=212, outline=(255, 255, 255, 40 if dark else 160), width=10)
    img.alpha_composite(border)
    return img

def main():
    OUT.mkdir(exist_ok=True)
    for name, dark in [("icon-dark", True), ("icon-light", False)]:
        im = build(dark)
        im.save(OUT / (name + ".png"))
        print("wrote", OUT / (name + ".png"))
    # Install the chosen dark variant as the Android launcher icon.
    icon = build(True)
    icon.resize((512, 512), Image.LANCZOS).save(OUT / "world-map-icon.png")
    sizes = {
        "mipmap-mdpi": 48, "mipmap-hdpi": 72, "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144, "mipmap-xxxhdpi": 192,
    }
    res = ROOT / "android" / "res"
    for d, sz in sizes.items():
        dest = res / d / "ic_launcher.png"
        if dest.parent.exists():
            icon.resize((sz, sz), Image.LANCZOS).save(dest)
            print("wrote", dest, sz)
    dest = res / "mipmap" / "ic_launcher.png"
    if dest.parent.exists():
        icon.resize((432, 432), Image.LANCZOS).save(dest)
        print("wrote", dest, 432)

if __name__ == "__main__":
    main()
