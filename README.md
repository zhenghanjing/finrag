# FinRAG: Two-Stage Hybrid Retrieval and Row-Level Attribution for Financial Table QA

Code for the CS 6170 (AI Capstone, Northeastern University, Fall 2026) final project
*"Enhancing Financial Research Report QA via Two-Stage Hybrid Retrieval and Context Attribution"*
by Zhenghan Jing.

The project asks two questions about retrieval-augmented generation (RAG) over annual reports that mix text and tables:

- **RQ1.** Does a two-stage pipeline (structure-aware table parsing, BM25 + dense fusion with RRF, cross-encoder reranking) beat single-stage RAG on retrieval and answer accuracy?
- **RQ2.** Can attention-based attribution trace a generated figure back to the table row or sentence it came from, better than the model's own citations?

## Main results

FinQA test set (1,147 questions) over all 2,789 FinQA report pages; generation on 500 questions with Qwen2.5-7B-Instruct.
Answer accuracy is reported on the 467 questions whose operands are not already stated in the question.

| Setting | Retrieval MRR@3 | Answer accuracy (Number Match) |
| --- | --- | --- |
| No retrieval | - | 2.8% |
| Single-stage RAG (dense, fixed chunks) | 55.4 | 16.1% |
| Two-stage (fixed chunks) | 67.7 | 21.8% |
| Two-stage (structure-aware chunks) | 69.3 | 19.7% |
| Two-stage (fixed chunks + company/year metadata) | 86.9 | **27.6%** |
| Two-stage (structure-aware + metadata + neighbouring rows) | **88.2** | 26.3% |
| Gold page in context (upper bound) | - | 36.0% |

| Attribution, Hit@1 | Structure + metadata | Gold page |
| --- | --- | --- |
| Random line | 6.5 | 7.2 |
| Number string match | 75.0 | 76.9 |
| Model's own citation | 70.1 | 77.5 |
| **Attention mass** | **79.5** | **84.3** |

Findings in short:
two-stage retrieval and document metadata both give significant gains;
structure-aware parsing does not improve accuracy (row chunks fragment multi-row evidence) but enables row-level attribution;
attention locates the source row significantly more often than the model's self-citation.
All differences are tested with paired bootstrap (10,000 resamples). See the final report for details.

## Pipeline

```
report page -> chunking (whole page | fixed 512-char | structure-aware rows, +/- metadata)
            -> BM25 (top-200) + dense bge-m3 (top-200) -> RRF (k = 60)
            -> bge-reranker-large on the top-50 -> Qwen2.5-7B-Instruct (3,000-char context)
            -> Answer / Calculation / Evidence -> attention attribution to a context row
```

## Setup

Tested on Windows 11, Python 3.11, PyTorch 2.11 + CUDA 12.8, one RTX 5090 (32 GB).

```powershell
pip install -r requirements.txt     # install a CUDA build of PyTorch first
$env:PYTHONUTF8 = "1"
```

FinQA is downloaded automatically from [czyssrs/FinQA](https://github.com/czyssrs/FinQA).
The reformulated questions and company metadata come from
[T²-RAGBench](https://huggingface.co/datasets/G4KMU/t2-ragbench) through the `datasets` library.
Models (bge-m3, bge-reranker-large, Qwen2.5-7B-Instruct; about 17 GB) are downloaded from Hugging Face on first use.

## Reproducing the results

```powershell
.\run_all.ps1      # main experiments: retrieval, generation, attribution, tables   (~1-1.5 h)
.\run_extra.ps1    # error analysis, metadata ablation, hyper-parameter sweep        (~35 min)
```

Or step by step:

| Script | What it does | Output |
| --- | --- | --- |
| `retrieve.py` | 4 retrievers x chunkings (`doc fixed structure fixed_ctx structure_ctx`) | `runs/retrieval_*.jsonl` |
| `generate.py` | LLM answers in up to 7 settings; `--settings` reruns only some and keeps the rest | `runs/generation.jsonl` |
| `attribute.py` | random / number match / citation / attention attribution vs. FinQA `gold_inds` | `runs/attribution.jsonl` |
| `analyze.py` | bootstrap CIs, paired tests, figures | `results/poster_tables.md`, `results/*.png` |
| `subset_analysis.py` | splits questions by whether the operands are already in the question | `results/poster_tables_subset.md` |
| `error_analysis.py` | assigns every wrong answer to one cause | `results/error_analysis.md` |
| `sweep.py` | RRF k and reranker pool sweep | `results/sweep.md` |
| `common.py` | data loading, chunking, metrics, number matching | - |

All random choices use seed 0. Quick CPU-only smoke test without downloading any model:

```powershell
python retrieve.py --dense-model tfidf --reranker lexical --n-queries 50 --query-source finqa
python generate.py --model mock --n-queries 20
python attribute.py --no-attention
python analyze.py
```

## Notes and limitations

- FinQA part of T²-RAGBench only (not ConvFinQA or TAT-DQA).
- Attribution is evaluated at row level, the granularity of FinQA's annotations.
- Faithfulness is measured by number grounding (numbers in the model's calculation that occur in the context), not by an LLM judge.
- The reranker is open-source, unlike the commercial reranker in Akarsu et al. (2026), so absolute numbers are not directly comparable.

A Chinese step-by-step guide is in [`docs/USAGE_zh.md`](docs/USAGE_zh.md).

## License

MIT. FinQA and T²-RAGBench data and the pretrained models keep their own licenses.
