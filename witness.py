"""Manuscript Reconstruction Bench · public edition. No service, account or model is required."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

from benchlib import aliases, decode, parse_answers, read, safe_image, sha
from practice.arrangement import parse as parse_arrangement

ROOT=Path(__file__).resolve().parent
PRACTICE=ROOT/"practice"
TRACKS=("practice","knowledge")


def dump(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False)


def load_questions(track):
    path=ROOT/track/"questions.jsonl"
    info=decode((ROOT/"inventory.json").read_bytes())[track]
    if sha(path)!=info["sha256"]:
        raise ValueError("题面有改动，需恢复对应发行版")
    questions={q["id"]:q for q in read(path)}
    if len(questions)!=info["n"]:
        raise ValueError("题号有重复或题量不符")
    return questions


def check_answer(question, answer):
    if answer is None:
        return
    value = answer.strip()
    if "candidates" in question:
        options = [candidate["code"] for candidate in question["candidates"]]
    elif "choices" in question:
        options = question["choices"]
    elif "images" in question and "不接" in question["instruction"]:
        options = ("接", "不接")
    elif "pieces" in question and "groups" in question:
        codes = [piece["code"] for piece in question["pieces"]]
        if parse_arrangement(value, codes, question["groups"]) is None:
            raise ValueError(f"{question['id']} 编排须分为 {question['groups']} 组，每组至少两片，"
                             "每个代号恰用一次，组内用 - 连接，组间用 | 分隔")
        return
    else:
        return
    if value not in options:
        raise ValueError(f"{question['id']} 只能选择本题的一项：{'、'.join(options)}")


def image_index():
    index=decode((PRACTICE/"images.json").read_bytes())
    for name in index:
        safe_image(name)
    return index


def check_image(name,info):
    safe_image(name)
    path=PRACTICE/name
    if not path.is_file():
        raise FileNotFoundError(f"缺少图片 {name}，请先运行 python witness.py fetch")
    if path.stat().st_size!=info["bytes"] or sha(path)!=info["sha256"]:
        raise ValueError("图片与发行版不符 "+name)
    return path


def check_assets(full):
    index=image_index()
    needed={a for q in load_questions("practice").values() for a in aliases(q)}
    if set(index)!=needed:
        raise ValueError("题面与图片索引不一致")
    if full:
        for name,meta in index.items():
            check_image(name,meta)
    return len(index)


def acquire(path):
    meta=decode((ROOT/"assets.json").read_bytes())
    index=image_index()
    with TemporaryDirectory(dir=ROOT,prefix=".images-") as tmp:
        if path is None:
            path=Path(tmp)/"download.zip"
            with urlopen(meta["url"],timeout=120) as r, path.open("xb") as out:
                shutil.copyfileobj(r,out,length=256*1024)
        if path.stat().st_size!=meta["bytes"] or sha(path)!=meta["sha256"]:
            raise ValueError("题图包校验失败")
        with ZipFile(path) as z:
            if len(z.namelist())!=len(index) or set(z.namelist())!=set(index):
                raise ValueError("题图包目录不匹配")
            (PRACTICE/"images").mkdir(exist_ok=True)
            for name,entry in index.items():
                if z.getinfo(name).file_size!=entry["bytes"]:
                    raise ValueError("成员长度不匹配")
                dest=PRACTICE/name
                if dest.exists():
                    check_image(name,entry)
                    continue
                data=z.read(name)
                if hashlib.sha256(data).hexdigest()!=entry["sha256"]:
                    raise ValueError("成员摘要不匹配")
                pending=Path(tmp)/dest.name
                pending.write_bytes(data)
                pending.replace(dest)
    print(f"已核对 {len(index)} 幅图")


def packet(track,questions,qid,dest):
    prompt=questions[qid]
    images=image_index()
    paths=[(name,check_image(name,images[name])) for name in aliases(prompt)]
    dest.mkdir(parents=True,exist_ok=False)
    for name,path in paths:
        (dest/name).parent.mkdir(exist_ok=True)
        shutil.copyfile(path,dest/name)
    (dest/"question.json").write_text(dump(prompt)+"\n",encoding="utf8")
    print(dest)


def baseline(args,questions):
    if args.track=="practice":
        if args.mode not in {"abstain","first","hash","offline","arithmetic","ink","shape"}:
            raise ValueError("实测不支持此模式")
        if args.mode in {"offline","ink","shape"}:
            check_assets(True)
    elif args.mode not in {"abstain","first","hash","offline","length"}:
        raise ValueError("知识不支持此模式")
    predict=importlib.import_module(args.track+".baseline").predict
    args.out.mkdir(parents=True,exist_ok=False)
    with (args.out/"answers.jsonl").open("x",encoding="utf8") as out, \
         (args.out/"trace.jsonl").open("x",encoding="utf8") as trace:
        for q in questions.values():
            answer,detail=predict(q,ROOT/args.track,args.mode)
            print(dump({"id":q["id"],"answer":answer}),file=out)
            print(dump({"id":q["id"],"mode":args.mode,"detail":detail}),file=trace)
    print(args.out)


def main():
    parser=argparse.ArgumentParser(description="术数古籍实测与知识盲卷")
    modes=parser.add_subparsers(dest="action",required=True)
    fetch=modes.add_parser("fetch",help="下载或导入公开图包")
    fetch.add_argument("--zip",type=Path,help="手工下载的 practice-images.zip")
    modes.add_parser("verify").add_argument("--full",action="store_true",help="连同本机图片逐一核对")
    for name in ("packet","check","baseline","score"):
        task=modes.add_parser(name)
        task.add_argument("track",choices=TRACKS)
        if name=="packet":
            task.add_argument("id")
        if name in ("packet","baseline"):
            task.add_argument("out",type=Path)
        if name in ("check","score"):
            task.add_argument("answers",type=Path)
        if name=="score":
            task.add_argument("--key-dir",type=Path,required=True,help="主办方另行保管的本卷密钥目录")
        if name=="baseline":
            task.add_argument("--mode",default="offline")
    args=parser.parse_args()
    if args.action=="fetch":
        return acquire(args.zip)
    if args.action=="verify":
        print(dump({"practice":len(load_questions("practice")),"knowledge":len(load_questions("knowledge")),
                    "images":check_assets(args.full),"image_bytes_checked":args.full}))
        return
    questions=load_questions(args.track)
    if args.action=="packet":
        packet(args.track,questions,args.id,args.out)
    elif args.action=="baseline":
        baseline(args,questions)
    elif args.action=="check":
        answers=parse_answers(args.answers,questions)
        for key, row in answers.items():
            check_answer(questions[key], row["answer"])
        print(dump({"questions":len(questions),"rows":len(answers),
                    "abstained":sum(a["answer"] is None for a in answers.values()),
                    "missing":len(questions)-len(answers)}))
    elif args.action=="score":
        score=importlib.import_module(args.track+".score").score
        report,_=score(ROOT/args.track,args.key_dir,args.answers)
        print(dump(report))


if __name__=="__main__":
    main()

