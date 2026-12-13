# Text Witness Bench · 术数残卷复原与缀合

给出原先就有缺损的文字、散简或单片图像，考察模型能否交出可核对的复原文字、直接拼合关系、同册归属或整组次序。实测和知识各有独立的题号、提交文件及评分报告。

**公开版 v1.0.0** 包含 [261 个实测判断](practice/questions.jsonl)、[217 道知识题](knowledge/questions.jsonl)和 [324 幅匿名图像](https://github.com/Han-1413141/text-witness-bench/releases/download/v1.0.0/practice-images.zip)。图片单独随 [Release](https://github.com/Han-1413141/text-witness-bench/releases/tag/v1.0.0) 发布。代码和题面可以直接下载。答案、原件对应表、评分密钥和受限馆藏图片不在公开仓库。

[数据卡](DATA.md) · [资料来源与使用条件](SOURCES.md) · [分布与校验值](inventory.json)

## 快速使用

使用 Python 3.11 或更新版本。在仓库根目录运行。核对题面、导出文字题和检查答卷只用标准库。

```sh
python witness.py verify
python witness.py packet knowledge K-408ead4ebf3dd1 sample-k
python witness.py fetch
python witness.py verify --full
python witness.py packet practice P-17d06a3da9d284 sample-p
```

如果已经下载题图包，用 `python witness.py fetch --zip practice-images.zip` 导入。程序会核对压缩包及每张图片的 SHA-256。图像存放在 `practice/images/`。导出时指定新目录，每个目录只含一道题和该题需要的附件。请一次只给受试者一个目录，按题重置上下文，不提供其他题的回答或评语。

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

有本版匹配密钥的管理者可以用 `python witness.py score practice answers-p.jsonl --key-dir PATH` 或 `python witness.py score knowledge answers-k.jsonl --key-dir PATH` 生成正式报告。先核题号及题面、密钥文件的摘要。公开用户可复现盲卷与程序输出，不能仅凭公开材料取得官方命中数。请勿将真实密钥、答卷、工具轨迹或馆藏对应关系提交到公开仓库。

## 适用范围

这套题评估古籍整理。实物试合、损毁前记录、异本对读和学者复原有不同的证据强度。分项结果应同时说明依据和样本分组。这些材料不评价术数预测或干预效果。公开后应记录评测模型的训练截止日、检索条件和可能的题目接触情况。
