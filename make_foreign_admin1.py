#!/usr/bin/env python3
"""Foreign first-level boundary lines (NE 1:10m), excluding China/Taiwan and
clipped to outside the GS(2016)1666 standard China outline."""
import json
from pathlib import Path
import shapefile
from shapely.geometry import shape, LineString, MultiLineString, Polygon, MultiPolygon
from shapely.ops import unary_union

ROOT=Path(__file__).resolve().parent
SRC=ROOT/'data-src'; A=ROOT/'assets'
SKIP={'CHN','TWN','HKG','MAC'}

def main():
    cg=json.loads((SRC/'standard_china_wgs84.json').read_text())
    china=shape({'type':'MultiPolygon','coordinates':[[[list(pt) for pt in ring] for ring in poly] for poly in cg['coordinates']]})
    sf=shapefile.Reader(str(SRC/'admin1lines10'/'ne_10m_admin_1_states_provinces_lines.shp'))
    fields=[f[0] for f in sf.fields[1:]]; ai=fields.index('ADM0_A3')
    lines=[]
    for sh,rec in zip(sf.iterShapes(), sf.iterRecords()):
        if rec[ai] in SKIP: continue
        ends=list(sh.parts)+[len(sh.points)]
        for a,b in zip(ends,ends[1:]):
            pts=[(p[0],p[1]) for p in sh.points[a:b]]
            if len(pts)>=2: lines.append(LineString(pts))
    u=unary_union(lines)
    out=u.difference(china.buffer(0.0005)).simplify(0.006,preserve_topology=False)
    geoms=[out] if out.geom_type=='LineString' else list(getattr(out,'geoms',[]))
    arr=[]
    for g in geoms:
        if g.geom_type not in ('LineString','LinearRing'): continue
        flat=[]
        for lon,lat in g.coords: flat.extend((round(lon,3),round(lat,3)))
        if len(flat)>=4: arr.append(flat)
    (A/'foreign-admin1.json').write_text(json.dumps(arr,separators=(',',':')),encoding='utf-8')
    print('foreign admin1 parts',len(arr),'pts',sum(len(x)//2 for x in arr),'MiB',round((A/'foreign-admin1.json').stat().st_size/1024/1024,2))

if __name__=='__main__': main()
