#!/usr/bin/env python3
"""Download DataV GeoAtlas province/city polygon files for China county boundaries."""
import json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
ROOT=Path('/root/workspace/globe-preview/data-src')
OUT=ROOT/'datav_bounds'; OUT.mkdir(exist_ok=True)
BASE='https://geo.datav.aliyun.com/areas_v3/bound/{code}_full.json'
UA={'User-Agent':'Mozilla/5.0 (globe-preview data prep)'}
admin=json.loads((ROOT/'datav_admin.json').read_text())
codes=set()
for p in admin['provinces']: codes.add(int(p['code']))
for c in admin['cities']:
    codes.add(int(c['code'])); codes.add(int(c['province']))
for c in admin['counties']:
    codes.add(int(c['province']))
    if c.get('city'): codes.add(int(c['city']))
codes.add(100000)
def fetch(code):
    p=OUT/f'{code}_full.json'
    if p.exists() and p.stat().st_size>1000:
        try:
            d=json.loads(p.read_text()); return code,True,len(d.get('features',[]))
        except Exception: pass
    for attempt in range(4):
        try:
            req=urllib.request.Request(BASE.format(code=code),headers=UA)
            with urllib.request.urlopen(req,timeout=30) as r: data=r.read()
            if len(data)>1000:
                d=json.loads(data); p.write_bytes(data)
                return code,True,len(d.get('features',[]))
        except Exception as e:
            last=e; time.sleep(1.0+attempt)
    print('FAIL',code,last,flush=True); return code,False,0
start=time.time()
with ThreadPoolExecutor(max_workers=10) as ex:
    futs=[ex.submit(fetch,c) for c in sorted(codes)]
    ok=0
    for fut in as_completed(futs):
        code,good,n=fut.result(); ok+=1 if good else 0
        if ok%40==0: print('done',ok,'/',len(codes),flush=True)
print('finished',ok,'/',len(codes),'sec',round(time.time()-start,1),flush=True)
