# FinRAG：两阶段混合检索 + 单元格级归因（CS 6170 项目代码）

对应 proposal 的 RQ1（检索与忠实度）和 RQ2（归因）。midterm 之后还没做的三块全部在这里：
structure-aware chunking、端到端生成（Number Match + faithfulness），以及 attribution。

## 文件

| 文件 | 作用 | 输出 |
| --- | --- | --- |
| `common.py` | 数据加载、三种切分、指标、数字匹配 | - |
| `retrieve.py` | 3 种切分 × 4 种检索器（Dense / BM25 / Hybrid RRF / Two-stage） | `runs/retrieval_*.jsonl`、`retrieval_summary.csv` |
| `generate.py` | Qwen2.5-7B 在 5 种设置下作答 | `runs/generation.jsonl`、`generation_summary.csv` |
| `attribute.py` | 4 种归因方法与 FinQA `gold_inds` 对比 | `runs/attribution.jsonl`、`attribution_summary.csv` |
| `analyze.py` | bootstrap 置信区间、配对显著性检验、海报图表 | `results/poster_tables.md`、4 张 PNG |
| `run_all.ps1` | 一键跑完上面四步 | - |
| `subset_analysis.py` | 按"是否需要上下文"拆分生成结果 | `results/poster_tables_subset.md` |
| `error_analysis.py` | 实验 A：错误答案分类 | `results/error_analysis.md` |
| `sweep.py` | 实验 C：RRF k 值和 reranker 候选数 | `results/sweep.md` |
| `run_extra.ps1` | 一键跑完 final report 的三个补充实验 | - |

## 运行（Windows PowerShell，RTX 5090）

```powershell
cd finrag
pip install -r requirements.txt      # 不会动你现有的 torch cu128
.\run_all.ps1
```

第一次运行会自动下载 FinQA 数据（约 100 MB，来自 GitHub），以及这几个模型：bge-m3、bge-reranker-large、Qwen2.5-7B-Instruct（约 15 GB）。
在 5090 上全部跑完大约 1–1.5 小时。

也可以一步一步跑，先小规模试一下：

```powershell
python retrieve.py --n-queries 100          # 先 100 题试跑
python generate.py --n-queries 50
python attribute.py
python analyze.py
```

## 实验设计（海报可以直接用的描述）

**数据。** 检索语料是 FinQA train/dev/test 里全部 2,789 个财报页面，和 T²-RAGBench 的 FinQA 子集是同一批文档。查询是 1,147 道 FinQA 测试题。
每道题都带有 `gold_inds`，标出答案依赖的是哪几行表格、哪几句文字，用作检索证据和归因的标准答案。
默认会用 T²-RAGBench 改写过的独立问题（问题里带公司名和年份）。拿不到时（没装 `datasets`，或者无法访问 Hugging Face）会退回 FinQA 原题，
并在终端打印实际替换了多少题。

**三种切分。**
- `doc`：整页作为一个检索单元（Akarsu et al. 2026 的设置）
- `fixed`：把整页按 PDF 转文本的方式拍平，再切成 512 字符的块（重叠 64 字符），表格的列标题和数值会被分开
- `structure`：每一行表格单独成块，并写成"行名 | 列名: 数值"，前面加上表格的引导句；文字部分每 3 句一块

**检索指标。** 文档级的 Recall@1/5/10、MRR@3、nDCG@5。chunk 的排序取每个文档最高分的 chunk，映射回文档排序。
另加一个 **Evidence Recall**：在 3,000 字符的上下文预算内，gold 行和句子被放进 LLM 上下文的比例。
这个指标直接衡量切分方式对喂给 LLM 的证据有什么影响。

**生成。** 五种设置使用相同的上下文预算：不检索、单阶段 RAG（dense + fixed）、two-stage + fixed、two-stage + structure（完整 pipeline）、gold 页面（上限）。
- Number Match：和 FinQA 的执行结果比对，相对误差 1% 以内算对，允许百分号换算和四舍五入
- Number grounding：模型 Calculation 行里用到的数字，有多少能在上下文中找到。这是确定性的 faithfulness 代理指标
- Citation P/R：模型 Evidence 行引用的行号和 gold 的对比

**归因（RQ2）。** 只统计上下文里确实含有 gold 行的回答，比较四种方法找出的第一名是不是 gold 行（Hit@1 / Hit@3）：
1. Attention：生成的数字 token（Calculation 行）对每一行上下文的注意力总和，取上半部分层、各头平均
2. Citation：模型自己写的 Evidence 行
3. Number string match：和 Calculation 行共享数字最多的那一行（字符串基线）
4. Random：随机挑一行（机会水平）

**显著性。** 所有均值都附 95% bootstrap 置信区间；各组之间做配对 bootstrap 检验（10,000 次重采样）。

## 常见问题

- **显存不够或 OOM**：`generate.py --batch 4`；`retrieve.py --batch 32`
- **T²-RAGBench 替换数很低**：在终端日志里看 `attached to N/1147`。如果太低，加 `--query-source finqa`，并在海报上写明用的是 FinQA 原题
- **想换生成模型**：`--model meta-llama/Llama-3.1-8B-Instruct`。`generate.py` 和 `attribute.py` 必须用同一个模型
- **结果表格**在 `results/poster_tables.md`，图片在 `results/*.png`（300 dpi）

## 已知局限（建议写进海报）

- 只覆盖 FinQA，没有 ConvFinQA 和 TAT-DQA
- 生成只抽了 200 题，所以置信区间较宽
- Reranker 用的是开源的 bge-reranker-large，参考论文用的是商业 API
- Attention 权重不等于因果贡献，所以和 number string match 基线做了对比
- Number grounding 只检查数字是否出现在上下文里，没有检查语义层面的忠实度（RAGAS 可以作为后续工作）

## Final report 的补充实验（run_extra.ps1）

- **A. 错误分析**（`error_analysis.py`，只用 CPU）：每个答错的题归入一类：
  没有答案、算术失误（自己写的算式是对的）、检索遗漏、证据不全、用错了来源（数字来自别的年报）、算式错误、选错数字。
- **B. 带上下文的 structure 切分**（`--chunking structure_ctx`，生成设置 `two_stage_structure_ctx`）：
  每个块的检索文本前面加上公司名和年份；表格行展示给 LLM 时附带表头和上下相邻行；文档标题写明公司和年份。
  `generate.py` 和 `attribute.py` 只重跑指定的设置，其他设置的结果会保留。
- **B 的对照组**（`--chunking fixed_ctx`，生成设置 `two_stage_fixed_ctx`）：固定 512 字符切分，同样在每块前面加上公司名和年份，用来把"元数据"和"表格结构"的作用分开。
- **C. 超参数扫描**（`sweep.py`）：RRF k ∈ {10, 30, 60, 100}；reranker 候选数 ∈ {20, 50, 100}，
  reranker 只对前 100 个候选跑一次，较小的候选数复用同一批分数。
