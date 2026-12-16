#!/usr/bin/env python3
"""Build the 8K terrain texture used by the globe preview.

Source: Natural Earth II with shaded relief and water (1:50m), public domain.
Borders and labels are NOT baked in; the page draws them as vectors so line
weights and label sizes stay constant while zooming.
"""
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parent
BASE_TIF = ROOT / "data-src" / "ne2" / "NE2_50M_LC_SR_W.tif"
OUT = ROOT / "assets" / "earth-globe-8k.webp"
OUT_W, OUT_H = 8192, 4096


def main():
    print("loading Natural Earth II raster...", flush=True)
    im = Image.open(BASE_TIF).convert("RGB")
    im = im.resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
    # A little more contrast and colour so the globe holds up on the dark background.
    im = ImageEnhance.Color(im).enhance(1.22)
    im = ImageEnhance.Contrast(im).enhance(1.10)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=65, threshold=2))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    im.save(OUT, "WEBP", quality=87, method=6)
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024 / 1024:.2f} MiB)")


if __name__ == "__main__":
    main()
