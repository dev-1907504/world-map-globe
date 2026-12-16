#!/usr/bin/env python3
"""Filter label points against the standard China outline and add standard-map
South China Sea labels."""
import json, shutil
from pathlib import Path
from shapely.geometry import shape, Point
ROOT=Path(__file__).resolve().parent; A=ROOT/'assets'; SRC=ROOT/'data-src'
DROP_NAMES={'阿鲁纳恰尔邦','查谟-克什米尔邦','阿扎德克什米尔','拉达克'}
def main():
    labels=json.loads((A/'labels.json').read_text())
    cg=json.loads((SRC/'standard_china_wgs84.json').read_text())
    china=shape({'type':'MultiPolygon','coordinates':[[[list(pt) for pt in ring] for ring in poly] for poly in cg['coordinates']]})
    if not (A/'labels-prestandard.json').exists():
        shutil.copyfile(A/'labels.json', A/'labels-prestandard.json')
    out=[]
    removed=[]
    for lab in labels:
        if lab['k']==1 and lab['zh'] in DROP_NAMES:
            removed.append(lab['zh']); continue
        if lab['k']==1 and china.contains(Point(lab['x'], lab['y'])):
            removed.append(lab['zh']); continue
        out.append(lab)
    # A few explicit standard-map labels (WGS84). They are intentionally sparse.
    extra=[
        {"zh":"南海诸岛","x":114.55,"y":11.55,"z":3.2,"m":60.0,"k":1,"t":7,"p":0},
        {"zh":"钓鱼岛","x":123.47,"y":25.74,"z":8.8,"m":60.0,"k":1,"t":7,"p":0},
        {"zh":"赤尾屿","x":124.56,"y":25.92,"z":9.2,"m":60.0,"k":1,"t":7,"p":0},
        {"zh":"黄岩岛","x":117.75,"y":15.15,"z":8.8,"m":60.0,"k":1,"t":7,"p":0},
    ]
    out.extend(extra)
    (A/'labels.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('labels in/out',len(labels),len(out),'removed',removed,'added',[x['zh'] for x in extra],'MiB',round((A/'labels.json').stat().st_size/1024/1024,2))
if __name__=='__main__': main()
