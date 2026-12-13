# 甲骨缀合与古籍复原 AI 基准集

实测卷第一题给出一片甲骨的照片。**六片候选甲骨中，哪一片能沿断口拼回去？** 模型可以旋转、等比缩放图片，比对断口、刻痕和纹理。换成四枚散乱的历谱残简，模型要根据日次和干支辨认哪些简出自同一份历谱，再排出先后。

![261 项实测判断，324 幅题图，217 道独立知识题](assets/overview.svg)

[实测卷](practice/questions.jsonl) · [知识卷](knowledge/questions.jsonl) · [下载题图包](https://github.com/Han-1413141/manuscript-reconstruction-bench/releases/download/v1.0.0/practice-images.zip) · [数据卡](DATA.md) · [资料来源与使用条件](SOURCES.md)

**公开版可以导出试题、运行对照程序、检查答卷格式。正式判分另需研究方保管的评分文件。**

## 先试四枚历谱残简

[这道编联题](practice/questions.jsonl#L222)中的四枚简都记有岁首月的日次和当日干支。每份历谱各有两枚简，日期可以不相邻。

| 残简代号 | A | D | B | C |
| --- | --- | --- | --- | --- |
| 简文 | 六日 庚辰 | 廿六日 辛巳 | 廿一日 乙未 | 廿二日 丁丑 |

请把四枚简分成两组，每组按日次从小到大排列。组内用 `-` 连接，组间用 `|` 分隔。两组先后不限，每个代号恰用一次。

[下载 main 分支的代码和题目](https://github.com/Han-1413141/manuscript-reconstruction-bench/archive/refs/heads/main.zip)，解压后在仓库根目录用 Python 3.11 或更高版本运行。此题无需图包或第三方依赖。

```sh
python witness.py verify
python witness.py packet practice P-5ab9344bca028e sample-slips
```

把 `sample-slips/question.json` 交给模型即可。要试一道文献知识题，可以运行 `python witness.py packet knowledge K-408ead4ebf3dd1 sample-k`。

## 导出甲骨缀合题

```sh
python witness.py fetch
python witness.py verify --full
python witness.py packet practice P-17d06a3da9d284 sample-p
```

`fetch` 下载并核对 v1.0.0 的 [practice-images.zip](https://github.com/Han-1413141/manuscript-reconstruction-bench/releases/download/v1.0.0/practice-images.zip)（约 130 MB）。已有压缩包时，第一步改用 `python witness.py fetch --zip practice-images.zip`。[图包校验值](assets.json) · [逐图清单](practice/images.json)

把 `sample-p` 中的题面和七幅图一起交给多模态模型，只收一个候选代号。160 道配对题共用 23 组候选图。**每题单开会话**，避免模型从其他题的配对结果推断答案。再次出卷时请指定新目录。

## 用什么核对答案

| 实测任务 | 题量 | 核对依据 |
| --- | ---: | --- |
| 残片配对 | 160 | 甲骨照片、旧拓和写本的缀合或著录记录。直接相接与同属一版分开判定 |
| 缺文复原 | 93 | 48 题汉字残文、42 题泥板转写、3 题六十进位算表，依据损毁前记录、缀后读文或异本存文 |
| 简牍编联 | 6 | 依原物、出土记录或刊布位置核对整组次序，局部相邻只用于分析错误 |
| 断口试接 | 2 | 对照已发表的实物试接结果，判断“接”或“不接” |

实测题保留材料原有的残缺。261 项判断按甲骨缀合关系、原册或文献家族归为 185 组。知识卷另有 138 道简答题和 79 道四选一，按指定版本、校勘记录和整理规范判分。两卷分别报告成绩。

仓库公开了题面、出卷与评分代码、离线对照程序。图包只含获准分发的图片，第三方材料沿用各自的[许可与署名要求](SOURCES.md)。标准答案和受限馆藏原件由研究方另存。

## 提交答卷

两卷各交一份 UTF-8 JSONL，每行写入原题号 `id` 和字符串 `answer`。补文题只填缺口，知识选择题只写大写选项字母。已作答题可附 0 到 1 之间的 `confidence`。主动弃答用 JSON 空值 `null`。

```json
{"id":"P-17d06a3da9d284","answer":null}
```

```sh
python witness.py check practice answers-p.jsonl
python witness.py check knowledge answers-k.jsonl
```

`check` 核对题号、重复记录、候选代号和编排格式，列出弃答与缺答数量。两者都保留在全卷准确率的分母中。

<details>
<summary>复现离线对照程序</summary>

实测卷默认程序需要先下载题图。每次使用新的输出目录，程序生成答卷 `answers.jsonl` 和逐题记录 `trace.jsonl`，全程不读取标准答案。

```sh
python -m pip install Pillow numpy
python witness.py baseline practice runs/p
python witness.py baseline knowledge runs/k
python witness.py check practice runs/p/answers.jsonl
python witness.py check knowledge runs/k/answers.jsonl
```

实测卷默认比较图像颜色和可见文字规律。加上 `--mode shape`、`--mode ink` 或 `--mode arithmetic` 可分别考察轮廓、墨迹或算术规律。知识卷默认比较题干与选项的文字重合度，`--mode length` 改选最长选项，两种程序都对简答题弃答。两卷还支持 `--mode first`、`--mode hash` 和 `--mode abstain`。

</details>

<details>
<summary>用匹配的评分文件生成正式报告</summary>

`--key-dir` 应指向对应卷的评分目录，其中须同时包含 `seal.json` 和 `key.jsonl`。程序先核对题面、答案文件的校验值和题号，再按任务汇总成绩。

```sh
python witness.py score practice answers-p.jsonl --key-dir PATH/practice
python witness.py score knowledge answers-k.jsonl --key-dir PATH/knowledge
```

报告时列明题目分组、证据类型、作答覆盖率与已答正确率，同时记录模型版本、训练截止日、检索权限和已知的试题接触情况。

</details>

[五术 AI 基准集总目录](https://github.com/Han-1413141/five-arts-bench)
