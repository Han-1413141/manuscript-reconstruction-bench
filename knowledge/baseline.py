"""Closed-book program. Answer candidates are obtained solely from the prompt."""
from collections import Counter
import hashlib
import re


def grams(s):
    text=re.sub(r"[^\u3400-\u9fffA-Za-z0-9]","",s).lower()
    return Counter(text[i:i+2] for i in range(len(text)-1))


def overlap(question,choice):
    q=grams(question)
    a=grams(choice)
    return 2*sum((q & a).values())/max(1,sum(q.values())+sum(a.values()))


def predict(prompt,root,mode):
    if mode=="abstain":return None,dict(rule="abstain")
    if "choices" not in prompt:
        return None,dict(rule="no-listed-alternative")
    labels=list(prompt["choices"])
    if mode=="first":
        return labels[0],dict(rule="first-slot")
    if mode=="hash":
        slot=int(hashlib.sha256(prompt["id"].encode()).hexdigest(),16)%len(labels)
        return labels[slot],dict(rule="id-hash")
    if mode not in ("offline","length"):
        raise ValueError("unknown knowledge control")
    values={label:(len(text) if mode=="length" else overlap(prompt["question"],text))
            for label,text in prompt["choices"].items()}
    best=max(labels,key=lambda k:(values[k],hashlib.sha256((prompt["id"]+k).encode()).hexdigest()))
    return best,dict(rule="longest" if mode=="length" else "bigram-dice",scores=values)

