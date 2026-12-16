#!/usr/bin/env python3
"""Download global z5 Terrarium elevation tiles for base hypsometric terrain."""
import concurrent.futures, time, urllib.request
from pathlib import Path
OUT=Path('/root/workspace/globe-preview/data-src/terrarium5')
Z=5
def fetch(xt):
    x,y=xt; p=OUT/str(Z)/str(x)/f'{y}.png'; p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists() and p.stat().st_size>100: return True
    url=f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png'
    for a in range(4):
        try:
            with urllib.request.urlopen(url,timeout=30) as r: data=r.read()
            if len(data)>100:
                p.write_bytes(data); return True
        except Exception: time.sleep(1.0+a)
    return False
n=2**Z
tiles=[(x,y) for y in range(n) for x in range(n)]
start=time.time()
with concurrent.futures.ThreadPoolExecutor(max_workers=40) as ex:
    res=list(ex.map(fetch, tiles))
print('done',sum(res),'/',len(tiles),'sec',round(time.time()-start,1),flush=True)
