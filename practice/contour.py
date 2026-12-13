"""Training-free contour control for trimmed fragments. No learned weights or catalogue lookups."""
from __future__ import annotations
from functools import lru_cache
from math import atan2,hypot
from statistics import median

from PIL import Image

SAMPLES=80


def unit_border(binary,w,h):
    """Walk exposed cell edges clockwise and keep the largest exterior contour."""
    graph={}
    def add(a,b):
        graph.setdefault(a,[]).append(b)
    for j in range(h):
        row=j*w
        for i in range(w):
            k=row+i
            if not binary[k]:continue
            if not j or not binary[k-w]:add((i,j),(i+1,j))
            if i+1==w or not binary[k+1]:add((i+1,j),(i+1,j+1))
            if j+1==h or not binary[k+w]:add((i+1,j+1),(i,j+1))
            if not i or not binary[k-1]:add((i,j+1),(i,j))
    best=[]
    largest=0
    while graph:
        first=cursor=next(iter(graph))
        total=0
        contour=[]
        while cursor in graph:
            nxt=graph[cursor].pop()
            if not graph[cursor]:del graph[cursor]
            x,y=cursor
            total+=x*nxt[1]-nxt[0]*y
            contour.append(cursor)
            cursor=nxt
            if cursor==first:break
        if cursor==first and total>largest:
            largest=total
            best=contour
    return best


def points(path):
    from PIL import ImageFilter
    from benchlib import open_raster
    with open_raster(path) as raster:
        raster.thumbnail((168,168))
        mono=raster.convert("L")
    w,h=mono.size
    edge=[mono.getpixel((x,y)) for x in range(w) for y in (0,h-1)]
    edge.extend(mono.getpixel((x,y)) for y in range(h) for x in (0,w-1))
    background=median(edge)
    cutoff=max(105,min(232,background-25))
    mask=mono.point([255 if j<cutoff else 0 for j in range(256)])
    mask=mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    loop=unit_border(mask.tobytes(),w,h)
    if len(loop)<20:return None
    return [loop[len(loop)*i//SAMPLES] for i in range(SAMPLES)]


@lru_cache(maxsize=192)
def profiles(path):
    """Directional turning angle is invariant to translation, rotation and common scaling."""
    xy=points(path)
    if xy is None:return None
    result=[]
    for i,(x,y) in enumerate(xy):
        a,b=xy[(i-3)%SAMPLES]
        c,d=xy[(i+3)%SAMPLES]
        incoming=(x-a,y-b)
        outgoing=(c-x,d-y)
        turn=atan2(incoming[0]*outgoing[1]-incoming[1]*outgoing[0],
                   incoming[0]*outgoing[0]+incoming[1]*outgoing[1])
        result.append(turn)
    return result


def comparison(u,v):
    """Search for a pair of complementary arcs. Preset costs, no answer-dependent tuning."""
    if u is None or v is None:return None
    # At a contact, reading the second arc backwards should reverse its turn.
    import numpy as np
    a=np.asarray(u,dtype=np.float32)
    b=np.asarray(v[::-1],dtype=np.float32)
    loss=np.abs(a[:,None]+b[None,:])
    signal=np.abs(a[:,None])+np.abs(b[None,:])
    costs=loss.copy()
    strength=signal.copy()
    for step in range(1,13):
        costs+=np.roll(loss,(-step,-step),(0,1))
        strength+=np.roll(signal,(-step,-step),(0,1))
    # Discourage matching blank straight lines just because both have no features.
    ratio=(costs+1.2)/(strength+1.2)
    return round(float(np.min(ratio)),6)

