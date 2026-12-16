#!/usr/bin/env python3
"""Sample Terrarium DEM tiles into equirectangular elevation arrays for terrain."""
import math
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path('/root/workspace/globe-preview')
TILE=256

def merc_y(lat):
    return (1.0 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2.0

def mosaic(zoom, tiles_dir, x0, x1, y0, y1):
    w=(x1-x0+1)*TILE; h=(y1-y0+1)*TILE
    e=np.zeros((h,w),dtype=np.float32)
    for y in range(y0,y1+1):
        for x in range(x0,x1+1):
            p=Path(tiles_dir)/str(zoom)/str(x)/f'{y}.png'
            if not p.exists():
                print('missing',zoom,x,y); continue
            rgb=np.asarray(Image.open(p).convert('RGB'),dtype=np.float32)
            ev=rgb[...,0]*256.0+rgb[...,1]+rgb[...,2]/256.0-32768.0
            e[(y-y0)*TILE:(y-y0+1)*TILE,(x-x0)*TILE:(x-x0+1)*TILE]=ev
    return e

def bilinear(src, sx, sy):
    h,w=src.shape
    x0=np.floor(sx).astype(np.int32); y0=np.floor(sy).astype(np.int32)
    fx=(sx-x0).astype(np.float32); fy=(sy-y0).astype(np.float32)
    x0c=np.clip(x0,0,w-1); x1c=np.clip(x0+1,0,w-1)
    y0c=np.clip(y0,0,h-1); y1c=np.clip(y0+1,0,h-1)
    a=src[y0c][:,x0c]*(1-fx)[None,:]+src[y0c][:,x1c]*fx[None,:]
    b=src[y1c][:,x0c]*(1-fx)[None,:]+src[y1c][:,x1c]*fx[None,:]
    return a*(1-fy)[:,None]+b*fy[:,None]

def sample(mosaic_img, zoom, x0, y0, lon0, lon1, lat0, lat1, W, H):
    lons=lon0+(np.arange(W,dtype=np.float32)+0.5)/W*(lon1-lon0)
    sx=((lons+180.0)/360.0*(2**zoom)-x0)*TILE
    out=np.empty((H,W),dtype=np.float32)
    for r0 in range(0,H,512):
        r1=min(H,r0+512)
        lats=lat1-(np.arange(r0,r1,dtype=np.float32)+0.5)/H*(lat1-lat0)
        sy=(merc_y(lats)*(2**zoom)-y0)*TILE
        out[r0:r1]=bilinear(mosaic_img,sx,sy)
    return out

def main():
    # global base 8Kx4K
    g=mosaic(5, ROOT/'data-src'/'terrarium5', 0, 31, 0, 31)
    glob=sample(g,5,0,0,-180,180,-90,90,8192,4096)
    del g
    np.save(ROOT/'data-src'/'dem_global_8k.npy', glob.astype(np.float32))
    print('global',glob.shape,float(glob.min()),float(glob.max()))
    # East Asia detail 8Kx4K
    a=mosaic(7, ROOT/'data-src'/'terrarium7', 78, 120, 37, 63)
    asia=sample(a,7,78,37,40,160,0,60,8192,4096)
    del a
    np.save(ROOT/'data-src'/'dem_asia_8k.npy', asia.astype(np.float32))
    print('asia',asia.shape,float(asia.min()),float(asia.max()))

if __name__=='__main__': main()
