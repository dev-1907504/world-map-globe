import concurrent.futures, math, time, urllib.request
from pathlib import Path
OUT=Path('/root/workspace/globe-preview/data-src/terrarium7')
Z=7
def deg2num(lat, lon, z):
    n=2.0**z
    return (lon+180.0)/360.0*n, (1.0-math.asinh(math.tan(math.radians(lat)))/math.pi)/2.0*n
x0,y0=deg2num(60,40,Z); x1,y1=deg2num(0,160,Z)
xmin,xmax,ymin,ymax=int(math.floor(x0)),int(math.floor(x1)),int(math.floor(y0)),int(math.floor(y1))
tiles=[(x,y) for y in range(ymin, min(ymax,64)) for x in range(xmin,xmax+1)]
need=[(x,y) for x,y in tiles if not (OUT/str(Z)/str(x)/f'{y}.png').exists() or (OUT/str(Z)/str(x)/f'{y}.png').stat().st_size<100]
print('need',len(need),flush=True)
def fetch(xt):
    x,y=xt; p=OUT/str(Z)/str(x)/f'{y}.png'; p.parent.mkdir(parents=True,exist_ok=True)
    url=f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png'
    for a in range(3):
        try:
            with urllib.request.urlopen(url,timeout=30) as r: data=r.read()
            if len(data)>100:
                p.write_bytes(data); return True
        except Exception: time.sleep(1.0)
    return False
start=time.time()
with concurrent.futures.ThreadPoolExecutor(max_workers=40) as ex:
    res=list(ex.map(fetch, need))
print('done',sum(res),'/',len(need),'sec',round(time.time()-start,1),flush=True)
