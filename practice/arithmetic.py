"""Blind, dictionary-free controls for tabulated products. No edition or answer lookup."""
from __future__ import annotations
from functools import lru_cache
import re

DIGITS="零一二三四五六七八九"
MARK="⟦待补⟧"
OTHER="⟦残⟧"


def show(n):
    tens,units=divmod(n,10)
    if tens==0:
        return DIGITS[units]
    return (DIGITS[tens] if tens>1 else "")+"十"+(DIGITS[units] if units else "")


@lru_cache(maxsize=1)
def equations():
    out=[]
    for a in range(1,10):
        for b in range(1,10):
            product=a*b
            spellings=[(show(product),"normal")]
            if product<10:
                spellings.extend([(head+show(product),head) for head in ("如","得")])
            tens,units=divmod(product,10)
            for glyph,value in [("廿",2),("卄",2),("卅",3),("卌",4)]:
                if tens==value:
                    spellings.append((glyph+(DIGITS[units] if units else ""),"compact"))
            for value,k in spellings:
                out.append((DIGITS[a]+DIGITS[b]+value,a,b,k))
    return tuple(out)


def transitions(a,b,c,d):
    """Neighbouring formulae may run by row, by column or by adjacent pairs."""
    if (a==c and abs(b-d)==1) or (b==d and abs(a-c)==1):
        return 3
    if a-c==b-d and abs(a-c)==1:
        return 2
    return int(a==c or b==d)


def multiplication(fragment):
    stripped=re.sub(r"\s+","",fragment)
    visible=stripped.replace(MARK,"").replace(OTHER,"")
    if not visible or re.search("[^一二三四五六七八九十廿卄卅卌如得]",visible):
        return None,{"rule":"outside-product-alphabet"}
    target=next(part for part in stripped.split(OTHER) if MARK in part)
    left,right=target.split(MARK)
    has_compact=bool(re.search("[廿卄卅卌]",visible))
    observed={eq for eq,_,_,_ in equations() if eq in fragment.replace(" ","")}
    @lru_cache(None)
    def best_run(rem,a,b,before):
        if not rem:
            return (0,0)
        best=(0,0)
        for term,c,d,_ in equations():
            if (rem.endswith(term) if before else rem.startswith(term)):
                extra=rem[:-len(term)] if before else rem[len(term):]
                done,steps=best_run(extra,c,d,before)
                best=max(best,(len(term)+done,transitions(a,b,c,d)+steps))
        return best
    proposals={}
    for eq,a,b,style in equations():
        for u in range(len(eq)):
            if not left.endswith(eq[:u]):
                continue
            for v in range(u+1,len(eq)+1):
                if not right.startswith(eq[v:]):
                    continue
                used=u+len(eq)-v
                if used<2:
                    continue
                head=left[:len(left)-u]
                tail=right[len(eq)-v:]
                lsize,lt=best_run(head,a,b,True)
                rsize,rt=best_run(tail,a,b,False)
                if not (lsize or rsize or observed or used>=3):
                    continue
                # A gap with no adjacent intact expression is weak evidence.
                # Keep a tie as abstention instead of picking the first spelling.
                style_bonus=(int(has_compact) if style=="compact" else
                              int(style in visible) if style in ("得","如") else
                              int(not has_compact))
                if style=="compact" and eq[2] in visible:
                    style_bonus+=1
                score=(lsize+used+rsize,lt+rt,used,style_bonus)
                answer=eq[u:v]
                if answer not in proposals or score>proposals[answer]:
                    proposals[answer]=score
    if not proposals:
        return None,{"rule":"no-product-fit"}
    high=max(proposals.values())
    choices=sorted(word for word in proposals if proposals[word]==high)
    return (choices[0] if len(choices)==1 else None),dict(rule="product-alignment",
            distinct_proposals=len(proposals),tied=len(choices),alignment=high)


def read60(s):
    result=0
    for t in s.split("."):
        k=int(t)
        if k>59:
            raise ValueError("base-60 digit")
        result=60*result+k
    return result


def print60(n):
    fields=[]
    while n or not fields:
        n,digit=divmod(n,60)
        fields.append(str(digit))
    return ".".join(reversed(fields))


def table_header(fragment):
    """A stated multiplicand is sufficient even with no adjacent complete result."""
    lines=fragment.replace("#","").splitlines()
    values={m[1] for line in lines if (m:=re.match(r"^\s*(\d+(?:\.\d+)*)\s+a-ra2\b",line))}
    if len(values)!=1:
        return None,{"rule":"missing-table-header"}
    coefficient=read60(next(iter(values)))
    fitted=None
    factor=None
    for line in lines:
        m=re.search(r"\ba-ra2\s+(\d+(?:\.\d+)*)\s*&\s*(\S+)",line)
        if not m:
            continue
        value=print60(coefficient*read60(m[1]))
        if MARK in m[2]:
            prefix,suffix=m[2].split(MARK)
            if value.startswith(prefix) and value.endswith(suffix) and len(value)>len(prefix)+len(suffix):
                fitted=value[len(prefix):len(value)-len(suffix)]
                factor=m[1]
        elif OTHER not in m[2] and value!=m[2]:
            return None,{"rule":"header-inconsistent"}
    return fitted,dict(rule="base60-table-header",coefficient=coefficient,factor=factor)


def predict(task,progression):
    line=task.get("fragment")
    if not line:
        return None,{"rule":"not-text"}
    if "六十进位" in task["instruction"]:
        guess,method=table_header(line)
        if guess is not None:
            return guess,method
        return progression(line)
    return multiplication(line)

