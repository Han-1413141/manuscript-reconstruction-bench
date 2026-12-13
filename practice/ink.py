"""Color-free diagnostic. Only a binary map of locally dark strokes reaches the matcher."""
from __future__ import annotations
import math
from functools import lru_cache


def ink_page(image):
    from PIL import ImageChops,ImageFilter
    grey=image.convert("L")
    width,height=grey.size
    radius=max(2,min(12,round(min(width,height)/22)))
    background=grey.filter(ImageFilter.GaussianBlur(radius))
    # A relative threshold removes uniform paper color. Gradual changes in
    # exposure are suppressed, though remaining borders and shadows can matter.
    threshold=background.point(lambda x:max(0,round(x*0.86)-3))
    strokes=ImageChops.subtract(threshold,grey)
    return strokes.point(lambda value:0 if value>0 else 255,mode="1").convert("L")


def spectrum(axis):
    values=[x/sum(axis) for x in axis] if sum(axis)>0 else [0]*len(axis)
    # Pool the distance between two dark pixels projected on an axis.
    # Absolute position on the scanner is irrelevant.
    bins=[0.0]*12
    for lag in range(min(96,len(values))):
        for a,b in zip(values,values[lag:]):
            bins[lag//8]+=a*b
    total=sum(bins) or 1.0
    return [v/total for v in bins]


@lru_cache(maxsize=112)
def signature(path):
    from PIL import Image,ImageOps,ImageChops
    from benchlib import open_raster
    with open_raster(path) as src:
        src.thumbnail((480,480))
        if src.mode=="L" and sum(src.histogram()[1:255])==0:
            binary=src.copy()
        else:
            binary=ink_page(src)
    ink=ImageOps.invert(binary)
    if ink.getbbox() is None:return None
    ink=ink.crop(ink.getbbox())
    canvas=ink.resize((192,192),Image.Resampling.BOX)
    output=[]
    for scale in (192,96,48,24,12):
        small=canvas.resize((scale,scale),Image.Resampling.BOX)
        values=small.histogram()
        output.extend([sum(values[i:i+16])/(scale**2) for i in range(0,256,16)])
    row=spectrum(canvas.resize((1,192),Image.Resampling.BOX).tobytes())
    col=spectrum(canvas.resize((192,1),Image.Resampling.BOX).tobytes())
    return output,row,col


def difference(a,b):
    if a is None or b is None:return None
    def distance(p,q):
        return sum((math.sqrt(x)-math.sqrt(y))**2 for x,y in zip(p,q))
    pooled=distance(a[0],b[0])/5
    upright=distance(a[1],b[1])+distance(a[2],b[2])
    rotated=distance(a[1],b[2])+distance(a[2],b[1])
    return pooled+min(upright,rotated)/2
