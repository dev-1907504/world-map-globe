#!/usr/bin/env python3
"""Generate a global 8K land mask from Natural Earth Admin-0 for terrain tinting."""
import json
from pathlib import Path
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'data-src'/'ne_10m_admin_0_countries.geojson'
OUT=ROOT/'assets'/'earth-landmask-8k.png'
def main():
    data=json.loads(SRC.read_text(encoding='utf-8'))
    scale=2; W,H=8192*scale,4096*scale
    img=Image.new('L',(W,H),0); draw=ImageDraw.Draw(img)
    for f in data['features']:
        g=f['geometry']; polys=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
        for poly in polys:
            ring=poly[0]; pts=[((lon+180)/360*W,(90-lat)/180*H) for lon,lat in ring]
            if len(pts)>=3: draw.polygon(pts,fill=255)
    img=img.resize((8192,4096),Image.Resampling.LANCZOS)
    img.save(OUT,'PNG',optimize=True)
    print('wrote',OUT,round(OUT.stat().st_size/1024/1024,2),'MiB')
if __name__=='__main__': main()
