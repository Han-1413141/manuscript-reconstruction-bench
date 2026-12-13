"""Only final answers are graded. No external services, source lookups or LLM judges."""
from collections import defaultdict
import random
import re

from benchlib import aggregate, parse_answers, ratio, stratify, text_normalize, unseal


def distance(ref, pred):
    """Levenshtein on NFC code points. Spaces and sign separators count."""
    last=list(range(len(pred)+1))
    for i,a in enumerate(ref,1):
        current=[i]
        for j,b in enumerate(pred,1):
            current.append(min(last[j]+1,current[j-1]+1,last[j-1]+(a!=b)))
        last=current
    return last[-1]


def intervals(rows, grouping=None):
    """Percentile intervals retain whole candidate trays and whole textual families."""
    field=grouping or ("tray" if all("tray" in r for r in rows) else "family")
    groups=defaultdict(list)
    for row in rows:groups[row[field]].append(row)
    n=len(groups)
    if n<5:return dict(unit=field,clusters=n,reason="不足五组，不估计区间")
    blocks=[(len(rows),sum(row["status"]=="right" for row in rows))
            for key,rows in sorted(groups.items())]
    rng=random.Random(120626)
    scores=[]
    for _ in range(2000):
        sample=rng.choices(blocks,k=n)
        scores.append(ratio(sum(b for a,b in sample),sum(a for a,b in sample)))
    scores.sort()
    return dict(unit=field,clusters=n,resamples=2000,seed=120626,percentile95=[scores[49],scores[1949]])


def summarize(rows):
    counts=aggregate(rows)
    counts.update(units=len({r["unit"] for r in rows}),
                  families=len({r["family"] for r in rows}))
    per_family=stratify(rows,"family")
    counts["macro_family_accuracy"]=ratio(sum(x["accuracy"] for x in per_family.values()),len(per_family))
    if all("tray" in r for r in rows):
        counts["trays"]=len({r["tray"] for r in rows})
        counts["uniform_expected_accuracy"]=ratio(sum(1/r["size"] for r in rows),len(rows))
        counts["by_tray"]=stratify(rows,"tray")
        counts["by_pool_size"]=stratify(rows,"size")
        counts["invalid_codes"]=sum(r.get("invalid_code",False) for r in rows)
    if all("edits" in r for r in rows):
        counts["by_length"]=stratify(rows,"length_bucket")
        counts["macro_family_cer"]=ratio(sum(x["cer"] for x in per_family.values()),len(per_family))
    if all("required_edges" in r for r in rows):
        counts["invalid_layouts"]=sum(r["invalid_layout"] for r in rows)
        counts["required_edges"]=sum(r["required_edges"] for r in rows)
        counts["matched_edges"]=sum(r["matching_edges"] for r in rows)
        counts["ordered_edge_recall"]=ratio(counts["matched_edges"],counts["required_edges"])
    if all("scroll_columns" in r for r in rows):
        counts["invalid_intervals"]=sum(r["invalid_interval"] for r in rows)
        counts["uniform_expected_accuracy"]=ratio(sum(1/(r["scroll_columns"]-r["piece_columns"]+1) for r in rows),len(rows))
    if all(r["kind"]=="continuity" for r in rows):
        counts["invalid_layouts"]=sum(r["invalid_layout"] for r in rows)
        counts["order_only_correct"]=sum(r["order_correct"] for r in rows)
        counts["by_axis"]=stratify(rows,"axis")
        from math import factorial
        counts["uniform_expected_accuracy"]=ratio(sum(1/(factorial(r["part_count"])*2**(r["part_count"]-1))
                                                         for r in rows),len(rows))
    if all(r["kind"]=="inspection" for r in rows):
        labels=("接","不接")
        table={s:{k:0 for k in (*labels,"abstain","missing","invalid")} for s in labels}
        for r in rows:
            value=r["status"] if r["status"] in ("missing","abstain") else r["observed"].strip()
            if r["status"] in ("right","wrong") and value not in labels:value="invalid"
            table[r["answer"]][value]+=1
        counts["truth_by_prediction"]=table
        recalls=[ratio(table[t][t],sum(table[t].values())) for t in labels]
        counts["balanced_accuracy"]=None if None in recalls else ratio(sum(recalls),2)
        counts["diagnostic_only"]=True
    if all(r["kind"] in ("arrangement","sequence_image") for r in rows):
        counts["primary_exact_n"]=sum(r["primary_exact"] for r in rows)
        counts["alternative_only_n"]=sum(r["status"]=="right" and not r["primary_exact"] for r in rows)
        counts["multiple_reference_n"]=sum(r["reference_count"]>1 for r in rows)
    counts["cluster_bootstrap_accuracy"]=intervals(rows)
    counts["by_split"]=stratify(rows,"split")
    counts["by_source"]=stratify(rows,"source")
    if all("release_split" in row for row in rows):
        counts["by_release_split"]=stratify(rows,"release_split")
        counts["by_input_release"]=stratify(rows,"input_release")
    counts["by_stratum"]=stratify(rows,"stratum")
    counts["by_condition"]=stratify(rows,"condition")
    if all("verification" in row for row in rows):
        counts["by_verification"]=stratify(rows,"verification")
    if all("broad_family" in row for row in rows):
        groups=stratify(rows,"broad_family")
        counts["broad_families"]=len(groups)
        counts["broad_macro_accuracy"]=ratio(sum(m["accuracy"] for m in groups.values()),len(groups))
        if len(groups)!=len(per_family):
            counts["broad_cluster_interval"]=intervals(rows,"broad_family")
            counts["by_broad_family"]=groups
            if all("cer" in group for group in groups.values()):
                counts["broad_macro_cer"]=ratio(sum(m["cer"] for m in groups.values()),len(groups))
    if all("has_old_reading" in r for r in rows):
        counts["by_old_reading"]=stratify(rows,"has_old_reading")
    if all("target_visible_again" in r for r in rows):
        counts["by_literal_occurrence"]=stratify(rows,"target_visible_again")
    return counts


def score(form,private,output):
    gold=unseal(form,private,"practice")
    answers=parse_answers(output,gold)
    details=[]
    buckets=defaultdict(list)
    for key,case in gold.items():
        rec=answers.get(key,{})
        pred=rec.get("answer")
        norm=text_normalize if case["kind"] in ("restore","chinese","numeral","image_restore") else str.strip
        expected=norm(case["answer"])
        observed=norm(pred) if pred is not None else ""
        if key not in answers:
            status="missing"
        elif pred is None:
            status="abstain"
        else:
            status="right" if observed==expected else "wrong"
        row=dict(case,observed=pred,status=status,confidence=rec.get("confidence"))
        if case["kind"]=="continuity":
            from practice.continuity import compare
            match=compare(pred,case)
            if match["joint_exact"]!=(status=="right"):
                raise ValueError("次序和接缝联合评分不一致")
            row.update(match)
        elif case["kind"] in ("arrangement","sequence_image"):
            from practice.arrangement import score_structure
            parts=score_structure(pred,case)
            if parts.pop("exact"):row["status"]="right"
            row.update(parts)
        elif case["kind"] in ("restore","chinese","numeral","image_restore"):
            row["length"]=len(expected)
            row["edits"]=distance(expected,observed)
            row["length_bucket"]="1" if len(expected)==1 else "2–4" if len(expected)<=4 else "5+"
        elif case["kind"]=="placement":
            valid=re.fullmatch(r"[1-9][0-9]{0,4}-[1-9][0-9]{0,4}",observed)
            if valid:
                begin,end=map(int,observed.split("-"))
                valid=begin<=end<=case["scroll_columns"] and end-begin+1==case["piece_columns"]
            row["invalid_interval"]=pred is not None and not valid
        elif "tray" in case:
            row["invalid_code"]=pred is not None and observed not in case.get("valid",[observed])
        details.append(row)
        buckets[case["kind"]].append(row)
    return dict(track="practice",n=len(details),overall=aggregate(details),units=len({x["unit"] for x in details}),
                families=len({x["family"] for x in details}),
                by_task={kind:summarize(group) for kind,group in sorted(buckets.items())}),details
