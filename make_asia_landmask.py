#!/usr/bin/env python3
"""Regional land mask for the East Asia terrain detail (40-160E, 0-60N)."""
import json
from pathlib import Path
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'assets'/'asia-landmask-8k.png'
LON0,LON1,LAT0,LAT1=40,160,0,60
def main():
    data=json.loads((ROOT/'data-src'/'ne_10m_admin_0_countries.geojson').read_text(encoding='utf-8'))
    W,H=8192,4096; scale=2
    img=Image.new('L',(W*scale,H*scale),0); draw=ImageDraw.Draw(img)
    for f in data['features']:
        g=f['geometry']; polys=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
        for poly in polys:
            pts=[((lon-LON0)/(LON1-LON0)*W*scale,(LAT1-lat)/(LAT1-LAT0)*H*scale) for lon,lat in poly[0]]
            if len(pts)>=3: draw.polygon(pts,fill=255)
    img=img.resize((W,H),Image.Resampling.LANCZOS)
    img.save(OUT,'PNG',optimize=True)
    print('wrote',OUT,OUT.stat().st_size)
if __name__=='__main__': main()
