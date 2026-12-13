"""A single blind answer encodes order and whether each boundary is a gap."""
from __future__ import annotations
from itertools import permutations
from statistics import median
import hashlib
import re

from benchlib import open_raster


def join(order,seams):
    if not 2<=len(order)<=16 or len(order)-1!=len(seams) or re.search(r"[^~-]",seams):
        raise ValueError("接缝数量不符")
    return order[0]+"".join(x+y for x,y in zip(seams,order[1:]))




def decode_solution(value,codes):
    if not isinstance(value,str):return None
    clean=value.strip()
    if not re.fullmatch(r"[A-Z](?:[~-][A-Z])+",clean):return None
    order=clean[::2]
    if sorted(order)!=sorted(codes):return None
    return order,clean[1::2]


def compare(predicted,record):
    expected=decode_solution(record["answer"],record["codes"])
    if expected is None:
        raise ValueError("原接缝证据编码错误")
    actual=decode_solution(predicted,record["codes"])
    return dict(invalid_layout=predicted is not None and actual is None,
                order_correct=actual is not None and expected[0]==actual[0],
                joint_exact=actual==expected)


def margin_profiles(path,axis):
    """Compute along-edge paper occupancy. No metadata, text recognition or fitted thresholds."""
    from PIL import Image
    with open_raster(path) as src:
        gray=src.convert("L")
    if axis=="vertical":
        changed=gray.transpose(Image.Transpose.ROTATE_90)
        gray.close()
        gray=changed
    with gray:
        with gray.resize((96,60),Image.Resampling.BILINEAR) as thumb:
            raw=thumb.tobytes()
    bg=sorted(raw)[int(len(raw)*.9)]
    def profile(edge):
        result=[]
        for y in range(3,57):
            line=raw[y*96:(y+1)*96]
            values=line if edge=="left" else line[::-1]
            dist=next((i for i in range(1,42) if max(values[i:i+3])<=bg-26),42)
            result.append(dist)
        return result
    return profile("left"),profile("right")


def predict(task,base,mode):
    pieces=task["pieces"]
    names=[p["code"] for p in pieces]
    if mode in ("ink","arithmetic","abstain"):
        return None,dict(rule="other-control")
    if mode in ("hash","first"):
        if mode=="hash":
            names.sort(key=lambda v:hashlib.sha256((task["id"]+v).encode()).hexdigest())
        return join(names,"-"*(len(names)-1)),dict(rule=mode+"-all-contiguous")
    if len(names)>7:
        return None,dict(rule="sequence-size-limit")
    profiles={p["code"]:margin_profiles(base/p["image"],task["reading_axis"]) for p in pieces}
    def fit(a,b):
        depths=[x+y for x,y in zip(profiles[a][1],profiles[b][0])]
        centre=median(depths)
        spread=median(abs(n-centre) for n in depths)
        return centre+spread
    layouts=[]
    for order in permutations(names):
        values=[fit(a,b) for a,b in zip(order,order[1:])]
        layouts.append((sum(values),order,values))
    layouts.sort()
    if layouts[0][0]==layouts[1][0]:
        return None,dict(rule="boundary-tie")
    _,best,cost=layouts[0]
    return join(best,"".join("-" if c<=16 else "~" for c in cost)),dict(
        rule="adjacent-margin-distance",boundary_costs=cost,threshold=16)

