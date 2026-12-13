"""Score only the submitted ordering/grouping of real fragments."""
from __future__ import annotations
import re


def canonical(groups):
    return "|".join(sorted("-".join(g) for g in groups))


def parse(value,codes,count):
    if not isinstance(value,str):return None
    if not re.fullmatch(r"[A-Z](?:-[A-Z])+(?:\|[A-Z](?:-[A-Z])+)*",value.strip()):
        return None
    groups=[p.split("-") for p in value.strip().split("|")]
    if len(groups)!=count or sorted(sum(groups,[]))!=sorted(codes):
        return None
    return groups


def edges(groups):
    if groups is None:return set()
    return {(a,b) for g in groups for a,b in zip(g,g[1:])}




def score_structure(answer,record):
    submitted=parse(answer,record["codes"],record["group_count"])
    ref=parse(record["answer"],record["codes"],record["group_count"])
    if ref is None:raise ValueError("标准排列格式错误")
    guessed=edges(submitted)
    targets=[ref]
    for other in record.get("alternative_answers",[]):
        layout=parse(other,record["codes"],record["group_count"])
        if layout is None:raise ValueError("并列参考排列格式错误")
        targets.append(layout)
    matching=max(len(guessed&edges(t)) for t in targets)
    hit=next((i for i,t in enumerate(targets) if submitted and canonical(submitted)==canonical(t)),None)
    return dict(exact=hit is not None,invalid_layout=answer is not None and submitted is None,
                required_edges=len(edges(ref)),matching_edges=matching,matched_reference=hit,
                primary_exact=hit==0,reference_count=len(targets))
