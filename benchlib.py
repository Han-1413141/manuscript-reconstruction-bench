"""公开卷的输入、匿名附件和评分接口。"""
from pathlib import Path
import hashlib
import json
import re
import unicodedata

def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unique(fields):
    obj = {}
    for key, val in fields:
        if key in obj:
            raise ValueError(f"字段重复 {key}")
        obj[key] = val
    return obj


def reject_number(val):
    raise ValueError(f"非法数值 {val}")


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_number)


def read(path: Path):
    with path.open("r", encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                raise ValueError(f"{path.name} 第 {number} 行为空")
            try:
                obj = decode(line)
            except (ValueError, RecursionError) as exc:
                raise ValueError(f"{path.name} 第 {number} 行不能解析") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"{path.name} 第 {number} 行不是对象")
            yield obj


def text_normalize(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def parse_answers(path: Path, expected):
    answers = {}
    for row in read(path):
        key = row.get("id")
        if not isinstance(key, str) or key not in expected:
            raise ValueError(f"未知题号 {key!r}")
        if key in answers:
            raise ValueError(f"题号重复 {key!r}，请将补测另存")
        if set(row) - {"id", "answer", "confidence"} or "answer" not in row:
            raise ValueError(f"{key} 需要 id 与 answer，只可另带 confidence")
        val = row["answer"]
        if val is not None:
            if type(val) is not str or not val.strip() or len(val)>512:
                raise ValueError(f"{key} 只能提交非空短字符串，弃答用 null")
            if any(unicodedata.category(ch) in {"Cs","Cc","Cf"} for ch in val):
                raise ValueError(f"{key} 含控制符或不可见格式字符")
        if "confidence" in row and (type(row["confidence"]) not in (int,float)
                                    or not 0 <= row["confidence"] <= 1 or val is None):
            raise ValueError(f"{key} 置信度应在 0 到 1 之间，仅对已答题提交")
        answers[key] = row
    if not answers:
        raise ValueError("答卷为空，须提供至少一条作答记录。主动弃答请提交 null")
    return answers


def ratio(a, b):
    return round(a / b, 6) if b else None


def aggregate(rows):
    count = len(rows)
    answered = sum(r["status"] in {"right","wrong"} for r in rows)
    exact = sum(r["status"]=="right" for r in rows)
    scored = dict(n=count, right=exact, answered=answered,
                  abstain=sum(r["status"]=="abstain" for r in rows),
                  missing=sum(r["status"]=="missing" for r in rows),
                  accuracy=ratio(exact,count), coverage=ratio(answered,count),
                  answered_accuracy=ratio(exact,answered))
    if rows and all("edits" in r for r in rows):
        scored.update(characters=sum(r["length"] for r in rows),
                      edits=sum(r["edits"] for r in rows))
        scored["cer"]=ratio(scored["edits"], scored["characters"])
    with_conf = [r for r in rows if r.get("confidence") is not None]
    if with_conf:
        scored["calibration_n"] = len(with_conf)
        scored["brier_correctness"] = ratio(sum((r["confidence"]-(r["status"]=="right"))**2
                                                   for r in with_conf), len(with_conf))
    return scored


def stratify(rows, field):
    return {key:aggregate([x for x in rows if x[field]==key]) for key in sorted({x[field] for x in rows})}


def aliases(prompt):
    paths=list(prompt.get("images",[]))
    paths.extend(p["image"] for p in prompt.get("pieces",[]) if "image" in p)
    if "query" in prompt:
        paths.append(prompt["query"])
        paths.extend(c["image"] for c in prompt["candidates"])
    return paths


def safe_image(alias):
    if not re.fullmatch(r"images/[0-9a-f]{20}\.png",alias):
        raise ValueError("图像路径不合法")



def open_raster(handle):
    from PIL import Image
    return Image.open(handle)


def unseal(form, private, track):
    seal = decode((private / "seal.json").read_bytes())
    if seal["config"]["track"] != track:
        raise ValueError("评分卷别不匹配")
    questions = form / "questions.jsonl"
    if sha(questions) != seal["inputs"]["questions.jsonl"] or sha(private / "key.jsonl") != seal["key"]:
        raise ValueError("试卷或密钥不匹配")
    ids = [row["id"] for row in read(questions)]
    keys = list(read(private / "key.jsonl"))
    if len(keys) != len(ids) or {case["id"] for case in keys} != set(ids):
        raise ValueError("题号不一致")
    return {case["id"]: case for case in keys}
