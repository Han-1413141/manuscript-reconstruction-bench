# 古籍残片拼合与文字复原 AI 基准集

给 AI 一张甲骨残片的照片和一组候选残片。**哪一片能沿着断口拼回去？** 模型可以旋转、缩放图片，比较边缘、刻痕和纹理，最后只交一个候选代号。

这是[实测卷](practice/questions.jsonl)的第一题。其他题会让模型给散乱的简牍排序，判断残片是否出自同一册，或补回原来就已缺损的文字。评分依据包括实物拼合记录、旧拓和其他版本留存的文字。

**261 项实测任务** · **324 幅题图** · **217 道独立知识题**

[看实测题](practice/questions.jsonl) · [看知识题](knowledge/questions.jsonl) · [下载题图](https://github.com/Han-1413141/text-witness-bench/releases/download/v1.0.0/practice-images.zip) · [按任务查看题量](DATA.md) · [资料来源与使用条件](SOURCES.md)

## 先把第一题交给模型

下载[公开版 v1.0.0](https://github.com/Han-1413141/text-witness-bench/releases/tag/v1.0.0) 的代码和题目。在仓库根目录用 Python 3.11 或更高版本运行。

```sh
python witness.py fetch
python witness.py verify --full
python witness.py packet practice P-17d06a3da9d284 sample-p
```

第一条命令下载题图，第二条核对文件，最后一条把这道题和所需图片放入 `sample-p`。给多模态模型看这个目录里的内容即可。每题各开一次会话。

只试文字题时，不用下载图片。以下命令会导出一道知识题。

```sh
python witness.py verify
python witness.py packet knowledge K-408ead4ebf3dd1 sample-k
```

已下载图片压缩包时，可用 `python witness.py fetch --zip practice-images.zip` 导入。详见[文件清单与校验值](inventory.json)。

**公开版能导出试题、复现对照程序的答案、检查答卷格式。** 正式判分另需与该版匹配的评分文件，答案和受限馆藏原件由研究方单独保管。

## 提交格式

两卷各交一份 UTF-8 JSONL。每行包含原题号 `id` 和字符串 `answer`。主动弃答填 JSON 空值 `null`。可选的 `confidence` 为 0 到 1 之间的数，仅用于已作答题。以下为格式示例。

```json
{"id":"P-17d06a3da9d284","answer":null}
```

配对题提交候选代号。整序题按题面要求用 `-` 连接组内各片，用 `|` 隔开不同组。补字题只写缺口的内容。知识选择题只写一个大写选项字母。不要在答案中加入解释。可用下列命令查重、查题号、核对答卷格式和遗漏数量。

```sh
python witness.py check practice answers-p.jsonl
python witness.py check knowledge answers-k.jsonl
```

## 离线对照与评分

```sh
python -m pip install Pillow numpy
python witness.py baseline practice runs/p
python witness.py baseline knowledge runs/k
python witness.py check practice runs/p/answers.jsonl
```

每次运行使用新目录，输出答卷和逐题程序轨迹。默认程序按颜色、可见文字模式或选项重合度作答。实测还可用 `--mode shape`、`--mode ink`、`--mode arithmetic` 单看断口、墨迹或算术规律。知识卷支持 `--mode length`。两卷均支持 `first`、`hash`、`abstain`。这些程序不会访问评分密钥。

有本版匹配密钥的管理者可以用 `python witness.py score practice answers-p.jsonl --key-dir PATH` 或 `python witness.py score knowledge answers-k.jsonl --key-dir PATH` 生成正式报告。评分前需核对题号、题面和评分文件的校验值。

## 适用范围

实物试合、损毁前记录、异本对读和学者复原有不同的证据强度。分项结果应同时说明依据和样本分组。公开后应记录评测模型的训练截止日、检索条件和可能的题目接触情况。


[五术 AI 基准集总目录](https://github.com/Han-1413141/five-arts-bench)
