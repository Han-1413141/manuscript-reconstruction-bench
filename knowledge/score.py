"""Independent exact-match assessment for the cited knowledge examination."""
from collections import Counter
from benchlib import aggregate,parse_answers,ratio,stratify,text_normalize,unseal


def score(form,private,output):
    gold=unseal(form,private,"knowledge")
    submissions=parse_answers(output,gold)
    rows=[]
    for key,entry in gold.items():
        record=submissions.get(key,{})
        val=record.get("answer")
        if key not in submissions:
            status="missing"
        elif val is None:
            status="abstain"
        else:
            allowed={text_normalize(x) for x in entry["accepted"]}
            status="right" if text_normalize(val) in allowed else "wrong"
        rows.append(dict(entry,observed=val,confidence=record.get("confidence"),status=status))
    stats=dict(track="knowledge",n=len(rows),overall=aggregate(rows))
    for field in ("kind","split","family","domain","source","level"):
        stats["by_"+field]=stratify(rows,field)
    stats["source_families"]=len(stats["by_family"])
    stats["macro_family_accuracy"]=ratio(sum(x["accuracy"] for x in stats["by_family"].values()),
                                         stats["source_families"])
    choices=[r for r in rows if r["kind"]=="choice"]
    if choices:
        stats["option_counts"]=dict(Counter(r["accepted"][0] for r in choices))
        stats["uniform_choice_expected_accuracy"]=0.25
    return stats,rows

