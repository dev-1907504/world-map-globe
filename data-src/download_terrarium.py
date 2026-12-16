import concurrent.futures, math, os, time, urllib.request
from pathlib import Path
ROOT=Path('/root/workspace/globe-preview/data-src')
OUT=ROOT/'terrarium7'
Z=7
def deg2num(lat, lon, z):
    n=2.0**z
    x=(lon+180.0)/360.0*n
    y=(1.0-math.asinh(math.tan(math.radians(lat)))/math.pi)/2.0*n
    return x,y
x0,y0=deg2num(60,40,Z); x1,y1=deg2num(0,160,Z)
xmin=int(math.floor(x0)); xmax=int(math.floor(x1)); ymin=int(math.floor(y0)); ymax=int(math.floor(y1))
# lat 0 is exactly tile 64; keep only tiles whose top is north of equator (0-60N)
tiles=[(x,y) for y in range(ymin, min(ymax, 64)) for x in range(xmin,xmax+1)]
print('tiles',len(tiles),'x',xmin,xmax,'y',ymin,min(ymax,64))
paths=[]
for x,y in tiles:
    p=OUT/str(Z)/str(x)/f'{y}.png'; paths.append(p)
    p.parent.mkdir(parents=True, exist_ok=True)
def fetch(args):
    x,y,p=args
    if p.exists() and p.stat().st_size>100: return True
    url=f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png'
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r: data=r.read()
            if len(data)>100:
                p.write_bytes(data); return True
        except Exception as e:
            time.sleep(1.5*(attempt+1))
    print('FAIL',x,y); return False
start=time.time()
with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
    res=list(ex.map(fetch, [(x,y,OUT/str(Z)/str(x)/f'{y}.png') for x,y in tiles]))
print('ok',sum(res),'fail',len(res)-sum(res),'sec',round(time.time()-start,1))
print('size MB',round(sum(p.stat().st_size for p in paths if p.exists())/1024/1024,1))
