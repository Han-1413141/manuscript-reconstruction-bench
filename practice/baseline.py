"""Deterministic controls that consume only the blind form."""
from collections import Counter
from functools import lru_cache
from benchlib import open_raster
import hashlib
import os
import re
for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"


def restore(fragment):
    mark="⟦待补⟧"
    lines=fragment.replace("#","").splitlines()
    here=next(line for line in lines if mark in line)
    prefix,suffix=here.split(mark)
    units=r"[\s.\-]"
    options=[]
    for line in lines:
        if line==here:
            continue
        for run in re.split(r"⟦残⟧|\bx\b",line):
            for i in range(len(run)):
                if i and not re.match(units,run[i-1]):continue
                for j in range(i+1,min(i+36,len(run))+1):
                    if j<len(run) and not re.match(units,run[j]):continue
                    guess=run[i:j]
                    if guess!=guess.strip(" .-"):continue
                    a=b=0
                    while a<min(len(prefix),i) and prefix[-a-1]==run[i-a-1]:a+=1
                    while b<min(len(suffix),len(run)-j) and suffix[b]==run[j+b]:b+=1
                    if min(a,b)>1 and a+b>=6:
                        options.append((a+b, min(a,b),-len(guess),guess))
    if options:
        return max(options)[-1],"parallel"
    words=re.split(r"[\s.\-:]+|⟦[^⟧]+⟧",fragment.replace("#",""))
    viable=[w for w in words if w and w!="x" and len(w)<20]
    if not viable:
        return None,"no-context"
    return Counter(viable).most_common(1)[0][0],"frequency"


@lru_cache(maxsize=220)
def histogram(path):
    from PIL import Image, ImageChops
    with open_raster(path) as image:
        image.thumbnail((320,320))
        rgb=image.convert("RGB")
    red,green,blue=rgb.split()
    low=ImageChops.darker(ImageChops.darker(red,green),blue)
    high=ImageChops.lighter(ImageChops.lighter(red,green),blue)
    mask=ImageChops.multiply(low.point(lambda c:255 if c<245 else 0),
                             high.point(lambda c:255 if c>20 else 0))
    mask=ImageChops.multiply(mask,ImageChops.subtract(blue,red).point(lambda c:255 if c<65 else 0))
    bins=rgb.histogram(mask) if mask.getbbox() else rgb.histogram()
    seen=sum(bins[:256])
    return [sum(bins[i:i+8])/seen for i in range(0,len(bins),8)]


def restore_chinese(fragment):
    prefix,suffix=fragment.split("⟦待补⟧")
    # Infer a missing term only when a visible ordered run supports it.
    for ring in ["子丑寅卯辰巳午未申酉戌亥","甲乙丙丁戊己庚辛壬癸"]:
        for i,ch in enumerate(ring):
            left="".join(ring[(i-j)%len(ring)] for j in range(3,0,-1))
            if prefix.endswith(left) and suffix.startswith(ring[(i+1)%len(ring)]):
                return ch,"cyclic-run"
    months=["一","二","三","四","五","六","七","八","九","十","十一","十二"]
    for i,total in enumerate(months):
        if prefix.endswith("".join(months[(i-j)%12]+"月" for j in (3,2,1))) and not suffix:
            return total+"月","month-run"
    letters=re.sub(r"⟦[^⟧]+⟧|\s|[•·○]","",fragment)
    if not letters:return None,"no-context"
    return Counter(letters).most_common(1)[0][0],"character-frequency"


def missing_number(fragment):
    """A blind arithmetic-progression control for visible columns in base 60."""
    mark="⟦待补⟧"
    rows=[line.split("&",1)[1].strip().replace("#","") if "&" in line else ""
          for line in fragment.splitlines()]
    target=next((i for i,s in enumerate(rows) if mark in s),None)
    if target is None:return None,dict(rule="gap-not-in-result-column")
    left,right=rows[target].split(mark)
    votes=set()
    for start in range(len(rows)-2):
        entries=rows[start:start+3]
        if not all(re.fullmatch(r"\d+(?:\.\d+)*",s) for s in entries):continue
        lengths={len(s.split(".")) for s in entries}
        if len(lengths)!=1:continue
        numbers=[]
        for s in entries:
            value=0
            for digit in s.split("."):value=60*value+int(digit)
            numbers.append(value)
        a,b,c=numbers
        if a+c!=2*b or a==b:continue
        proposal=a+(b-a)*(target-start)
        if proposal<0:continue
        digits=[]
        for _ in range(lengths.pop()):
            proposal,n=divmod(proposal,60)
            digits.insert(0,str(n))
        if proposal:continue
        text=".".join(digits)
        if text.startswith(left) and text.endswith(right) and len(text)>len(left)+len(right):
            votes.add(text[len(left):len(text)-len(right)])
    if len(votes)==1:
        return next(iter(votes)),dict(rule="constant-increment")
    return None,dict(rule="unresolved-increment",possibilities=len(votes))


def assemble(task,mode):
    candidates=task["pieces"]
    total=task["groups"]
    if mode in {"ink","shape"}:
        return None,{"rule":"not-applicable"}
    if mode in {"hash","first"}:
        order=[p["code"] for p in candidates]
        if mode=="hash":
            order.sort(key=lambda x:hashlib.sha256((task["id"]+x).encode()).hexdigest())
        return "|".join("-".join(order[k::total]) for k in range(total)),{"rule":mode+"-layout"}
    if all("image" in p or "column" in p for p in candidates):
        return None,{"rule":"no-image-transcription"}
    if all("section" in p for p in candidates):
        # One side has consecutive calendrical day names. Match like notation.
        def calendar_count(p):
            return len(re.findall("[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]",p["text"]))
        halves=[sorted([p for p in candidates if p["section"]==k],key=calendar_count)
                for k in ("上段","下段")]
        chains=[a["code"]+"-"+b["code"] for a,b in zip(*halves)]
        return "|".join(chains),{"rule":"align-day-name-density"}
    if total==1:
        # Use only lexical order within a recognizable series. Do not guess
        # the relative sequence of separate sections.
        for cycle in ("子丑寅卯辰巳午未申酉戌亥","建除滿平定執破危成收開閉"):
            ranks=[cycle.find(p["text"].strip("·")[:1]) for p in candidates]
            if min(ranks)>=0 and len(set(ranks))==len(ranks):
                return "-".join(p["code"] for i,p in sorted(zip(ranks,candidates))),{"rule":"known-order"}
        return None,{"rule":"unknown-start"}
    # Greedy joins by consecutive month starts, without looking up a specific year.
    cycle=["甲乙丙丁戊己庚辛壬癸"[i%10]+"子丑寅卯辰巳午未申酉戌亥"[i%12] for i in range(60)]
    if "依日次" in task["instruction"]:
        digits="〇一二三四五六七八九"
        names={("" if n<10 else "十" if n<20 else "廿" if n<30 else "卅")
               +(digits[n%10] if n%10 else ""):n for n in range(1,31)}
        bins={}
        for part in candidates:
            fields=part["text"].split("日")
            if len(fields)!=2 or fields[0] not in names or fields[1].strip() not in cycle:
                return None,dict(rule="no-confirmed-day")
            day=names[fields[0]]
            origin=(cycle.index(fields[1].strip())-day+1)%60
            bins.setdefault(origin,[]).append((day,part["code"]))
        if len(bins)!=total or any(len(group)<2 for group in bins.values()):
            return None,dict(rule="incomplete-day-bins")
        answer="|".join("-".join(code for _,code in sorted(group)) for group in bins.values())
        return answer,dict(rule="month-start-reconstruction")
    def month_numbers(p):
        day_names=re.findall("[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]",p["text"])
        return [cycle.index(x) for x in day_names if x in cycle]
    chains=[([p["code"]],month_numbers(p)) for p in candidates]
    while len(chains)>total:
        possible=[]
        for i,(left,days) in enumerate(chains):
            for j,(right,other) in enumerate(chains):
                if i==j or not days or not other:continue
                if (other[0]-days[-1])%60 in (29,30):
                    possible.append((len(left)+len(right),i,j))
        if not possible:break
        _,i,j=min(possible)
        chains[i]=(chains[i][0]+chains[j][0],chains[i][1]+chains[j][1])
        chains.pop(j)
    if len(chains)!=total or any(len(chain)<2 for chain,_ in chains):
        return None,{"rule":"no-complete-month-layout"}
    return "|".join("-".join(g) for g,_ in chains),{"rule":"month-spacing"}


def predict(task,base,mode):
    if mode=="abstain":return None,{"rule":"abstain"}
    if mode=="arithmetic":
        from practice.arithmetic import predict as rule
        return rule(task,missing_number)
    if "requested_script" in task:
        return None,{"rule":"no-glyph-recognizer"}
    if "reading_axis" in task:
        from practice.continuity import predict as predict_boundaries
        return predict_boundaries(task,base,mode)
    if "pieces" in task:return assemble(task,mode)
    if "fragment" in task:
        if mode in ("first","hash","shape","ink"):
            return None,{"rule":"no-options"}
        if "六十进位" in task["instruction"]:return missing_number(task["fragment"])
        procedure=restore if "ATF" in task["instruction"] else restore_chinese
        text,rule=procedure(task["fragment"])
        return text,{"rule":rule}
    if "scroll_columns" in task:
        if mode in ("shape","ink"):return None,{"rule":"other-control"}
        possible=task["scroll_columns"]-task["piece_columns"]+1
        if mode=="first":
            index=0
        elif mode=="hash":
            index=int(hashlib.sha256(task["id"].encode()).hexdigest(),16)%possible
        else:
            # Partition the lower third into equally wide column windows. Place
            # a fragment by the available space, without inspecting the target.
            from PIL import Image
            with open_raster(base / task["images"][0]) as im:
                grey=im.convert("L")
                bottom=grey.crop((0,2*grey.height//3,grey.width,grey.height))
            signals=list(bottom.resize((task["scroll_columns"],1),Image.Resampling.BOX).tobytes())[::-1]
            weights=[sum(signals[i:i+task["piece_columns"]]) for i in range(possible)]
            if weights.count(min(weights))!=1:return None,{"rule":"blank-margin","tie":True}
            index=weights.index(min(weights))
        return f"{index+1}-{index+task['piece_columns']}",{"rule":"blank-margin" if mode=="offline" else mode}
    if "images" in task:
        if mode in ("shape","ink"):
            return None,{"rule":"no-calibrated-threshold"}
        if mode=="hash":
            index=int(hashlib.sha256(task["id"].encode()).hexdigest(),16)%2
            return ("接","不接")[index],{"rule":"id-hash"}
        return "接",{"rule":"always-join"}
    candidates=task["candidates"]
    if mode=="first":
        return candidates[0]["code"],{"rule":"first-slot"}
    if mode=="hash":
        index=int(hashlib.sha256(task["id"].encode()).hexdigest(),16)%len(candidates)
        return candidates[index]["code"],{"rule":"id-hash"}
    if mode=="ink":
        if "甲骨" in task["instruction"]:
            return None,{"rule":"written-pages-only"}
        from practice.ink import signature as ink_features, difference
        query=ink_features(base/task["query"])
        distances=[difference(query,ink_features(base / c["image"])) for c in candidates]
        method="local-ink-distribution"
    elif mode=="shape":
        if "甲骨" not in task["instruction"] or "同一版甲骨" in task["instruction"]:
            return None,{"rule":"no-edge-expectation"}
        from practice.contour import profiles,comparison
        query=profiles(base/task["query"])
        distances=[comparison(query,profiles(base/c["image"])) for c in candidates]
        method="complementary-turns"
    else:
        signature=histogram(base/task["query"])
        distances=[sum(abs(x-y) for x,y in zip(signature,histogram(base/c["image"]))) for c in candidates]
        method="rgb-l1"
    available=[d for d in distances if d is not None]
    if not available:return None,{"rule":method,"distances":distances}
    winners=[i for i,d in enumerate(distances) if d==min(available)]
    if len(winners)!=1:return None,{"rule":method,"distances":distances,"tie":True}
    return candidates[winners[0]]["code"],{"rule":method,"distances":distances}
