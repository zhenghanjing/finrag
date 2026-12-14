# Poster tables

All values: mean [95% bootstrap CI], in %. Paired bootstrap tests use 10,000 resamples over the same queries.

## 1. Retrieval (FinQA test, n = 1147 questions, corpus = 2,789 report pages)

| Chunking | Retriever | Recall@1 | Recall@5 | MRR@3 | nDCG@5 | Evidence recall (3k-char context) |
| --- | --- | --- | --- | --- | --- | --- |
| Whole page | Dense | 41.6 [38.7, 44.5] | 68.4 [65.6, 71.0] | 50.2 [47.6, 52.9] | 56.1 [53.6, 58.5] | 43.0 [40.1, 45.9] |
| Whole page | BM25 | 56.8 [54.0, 59.7] | 84.3 [82.2, 86.3] | 66.8 [64.5, 69.2] | 72.2 [70.1, 74.3] | 57.2 [54.3, 60.0] |
| Whole page | Hybrid RRF | 52.7 [49.9, 55.5] | 80.7 [78.4, 83.0] | 62.2 [59.8, 64.7] | 68.1 [65.9, 70.3] | 53.4 [50.4, 56.1] |
| Whole page | Two-stage | 54.1 [51.3, 57.0] | 74.4 [71.8, 76.9] | 60.7 [58.1, 63.3] | 65.1 [62.7, 67.5] | 54.8 [51.9, 57.6] |
| Fixed 512-char | Dense | 45.5 [42.6, 48.4] | 76.9 [74.4, 79.3] | 55.4 [52.9, 57.9] | 62.3 [60.0, 64.6] | 55.1 [52.3, 57.8] |
| Fixed 512-char | BM25 | 57.2 [54.3, 60.1] | 83.3 [81.1, 85.4] | 66.2 [63.8, 68.6] | 71.5 [69.4, 73.7] | 61.8 [59.1, 64.4] |
| Fixed 512-char | Hybrid RRF | 56.2 [53.4, 59.1] | 84.5 [82.4, 86.6] | 65.7 [63.4, 68.1] | 71.6 [69.5, 73.7] | 63.6 [61.0, 66.2] |
| Fixed 512-char | Two-stage | 58.8 [55.9, 61.6] | 86.3 [84.3, 88.2] | 67.7 [65.3, 70.1] | 73.7 [71.6, 75.7] | 69.3 [66.8, 71.8] |
| Structure-aware | Dense | 48.6 [45.6, 51.4] | 77.7 [75.2, 80.0] | 57.7 [55.2, 60.2] | 64.1 [61.8, 66.4] | 55.3 [52.7, 58.0] |
| Structure-aware | BM25 | 57.4 [54.6, 60.2] | 83.3 [81.1, 85.4] | 65.6 [63.2, 68.1] | 71.3 [69.1, 73.5] | 63.5 [60.9, 66.0] |
| Structure-aware | Hybrid RRF | 59.3 [56.4, 62.2] | 85.7 [83.6, 87.7] | 68.4 [66.0, 70.8] | 73.9 [71.8, 76.0] | 65.9 [63.4, 68.4] |
| Structure-aware | Two-stage | 60.9 [58.2, 63.6] | 86.9 [84.9, 88.8] | 69.3 [66.9, 71.6] | 74.9 [72.9, 76.9] | 68.4 [66.0, 70.7] |
| Fixed + context | Dense | 73.6 [71.0, 76.1] | 95.0 [93.7, 96.3] | 82.1 [80.2, 83.9] | 85.8 [84.3, 87.3] | 80.2 [78.0, 82.3] |
| Fixed + context | BM25 | 71.6 [69.0, 74.2] | 94.2 [92.8, 95.5] | 80.1 [78.1, 82.0] | 84.3 [82.7, 85.9] | 75.3 [73.0, 77.6] |
| Fixed + context | Hybrid RRF | 77.7 [75.2, 80.0] | 97.7 [96.9, 98.5] | 85.5 [83.8, 87.2] | 89.2 [87.9, 90.4] | 82.0 [79.9, 83.9] |
| Fixed + context | Two-stage | 79.9 [77.6, 82.2] | 97.4 [96.4, 98.3] | 86.9 [85.3, 88.5] | 90.0 [88.7, 91.2] | 85.4 [83.6, 87.2] |
| Structure + context | Dense | 78.0 [75.6, 80.5] | 96.2 [95.0, 97.3] | 85.3 [83.5, 87.0] | 88.4 [86.9, 89.8] | 81.4 [79.3, 83.3] |
| Structure + context | BM25 | 75.4 [73.0, 77.9] | 94.8 [93.5, 96.0] | 82.5 [80.6, 84.4] | 86.2 [84.7, 87.8] | 76.3 [74.1, 78.5] |
| Structure + context | Hybrid RRF | 81.3 [79.0, 83.5] | 98.1 [97.3, 98.8] | 87.6 [86.1, 89.2] | 90.8 [89.6, 92.0] | 82.9 [81.0, 84.8] |
| Structure + context | Two-stage | 81.9 [79.6, 84.0] | 98.0 [97.1, 98.8] | 88.2 [86.7, 89.7] | 91.1 [89.9, 92.3] | 82.5 [80.6, 84.4] |

**Paired tests (retrieval)**

| Comparison | Δ [95% CI] | p |
| --- | --- | --- |
| MRR@3: BM25 vs Dense (fixed) | +10.8 pts [+8.2, +13.4] | p = 0.000 (**yes**) |
| MRR@3: Hybrid vs BM25 (fixed) | -0.5 pts [-2.4, +1.4] | p = 0.622 (no) |
| MRR@3: Two-stage vs Hybrid (fixed) | +2.0 pts [-0.4, +4.3] | p = 0.097 (no) |
| MRR@3: Structure vs Fixed (two-stage) | +1.6 pts [-0.7, +3.9] | p = 0.166 (no) |
| MRR@3: Full pipeline vs Single-stage dense (fixed) | +13.9 pts [+11.2, +16.7] | p = 0.000 (**yes**) |
| MRR@3: Structure+context vs Structure (two-stage) | +18.9 pts [+16.7, +21.1] | p = 0.000 (**yes**) |
| MRR@3: Fixed+context vs Fixed (two-stage) [metadata effect] | +19.2 pts [+17.0, +21.4] | p = 0.000 (**yes**) |
| MRR@3: Structure+context vs Fixed+context (two-stage) [structure effect] | +1.4 pts [-0.2, +2.9] | p = 0.078 (no) |
| MRR@3: Structure+context vs Fixed (two-stage) | +20.5 pts [+18.1, +22.9] | p = 0.000 (**yes**) |
| EvR: BM25 vs Dense (fixed) | +6.7 pts [+4.0, +9.4] | p = 0.000 (**yes**) |
| EvR: Hybrid vs BM25 (fixed) | +1.8 pts [-0.1, +3.8] | p = 0.063 (no) |
| EvR: Two-stage vs Hybrid (fixed) | +5.7 pts [+3.4, +7.9] | p = 0.000 (**yes**) |
| EvR: Structure vs Fixed (two-stage) | -1.0 pts [-3.6, +1.8] | p = 0.501 (no) |
| EvR: Full pipeline vs Single-stage dense (fixed) | +13.3 pts [+10.2, +16.4] | p = 0.000 (**yes**) |
| EvR: Structure+context vs Structure (two-stage) | +14.2 pts [+12.0, +16.3] | p = 0.000 (**yes**) |
| EvR: Fixed+context vs Fixed (two-stage) [metadata effect] | +16.1 pts [+13.9, +18.4] | p = 0.000 (**yes**) |
| EvR: Structure+context vs Fixed+context (two-stage) [structure effect] | -2.9 pts [-5.0, -0.8] | p = 0.006 (**yes**) |
| EvR: Structure+context vs Fixed (two-stage) | +13.2 pts [+10.5, +15.9] | p = 0.000 (**yes**) |

## 2. Generation (Qwen2.5-7B-Instruct, n = 500 questions)

| Setting | Number Match | Number grounding (faithfulness proxy) | Citation precision | Citation recall |
| --- | --- | --- | --- | --- |
| No retrieval | 7.0 [4.8, 9.4] | - | - | - |
| Single-stage RAG (dense, fixed) | 19.2 [15.8, 22.8] | 79.5 [76.5, 82.4] | - | - |
| Two-stage (fixed chunks) | 23.8 [20.2, 27.6] | 87.1 [84.7, 89.4] | - | - |
| Two-stage (structure-aware) | 22.0 [18.4, 25.8] | 85.4 [82.7, 88.0] | 42.7 [39.2, 46.0] | 51.8 [47.8, 55.8] |
| Two-stage (fixed + context) | 29.8 [26.0, 33.8] | 87.7 [85.2, 89.9] | - | - |
| Two-stage (structure + context) | 28.0 [24.2, 32.0] | 86.0 [83.3, 88.4] | 50.5 [47.4, 53.6] | 64.2 [60.5, 67.9] |
| Gold page (upper bound) | 37.8 [33.6, 42.2] | 90.6 [88.4, 92.6] | 58.1 [55.4, 60.9] | 74.4 [71.2, 77.4] |

**Paired tests (Number Match)**

| Comparison | Δ [95% CI] | p |
| --- | --- | --- |
| Two-stage (fixed chunks) vs Single-stage RAG (dense, fixed) | +4.6 pts [+1.0, +8.2] | p = 0.015 (**yes**) |
| Two-stage (structure-aware) vs Two-stage (fixed chunks) | -1.8 pts [-5.8, +2.2] | p = 0.413 (no) |
| Two-stage (structure-aware) vs Single-stage RAG (dense, fixed) | +2.8 pts [-1.2, +6.8] | p = 0.188 (no) |
| Single-stage RAG (dense, fixed) vs No retrieval | +12.2 pts [+8.8, +15.8] | p = 0.000 (**yes**) |
| Gold page (upper bound) vs Two-stage (structure-aware) | +15.8 pts [+11.4, +20.4] | p = 0.000 (**yes**) |
| Two-stage (structure + context) vs Two-stage (structure-aware) | +6.0 pts [+2.0, +10.2] | p = 0.004 (**yes**) |
| Two-stage (structure + context) vs Two-stage (fixed chunks) | +4.2 pts [-0.2, +8.6] | p = 0.061 (no) |
| Two-stage (structure + context) vs Single-stage RAG (dense, fixed) | +8.8 pts [+4.6, +13.0] | p = 0.000 (**yes**) |
| Two-stage (fixed + context) vs Two-stage (fixed chunks) | +6.0 pts [+2.4, +9.6] | p = 0.002 (**yes**) |
| Two-stage (structure + context) vs Two-stage (fixed + context) | -1.8 pts [-6.2, +2.6] | p = 0.441 (no) |

## 3. Attribution - two_stage_structure (n = 400 answers with a gold line in context; mean 19.3 candidate lines)

| Method | Hit@1 | Hit@3 (citation: any cited line correct) |
| --- | --- | --- |
| Random line | 7.5 [5.0, 10.2] | 19.5 [15.8, 23.2] |
| Number string match | 65.8 [61.0, 70.2] | 81.8 [77.8, 85.5] |
| Model's own citation | 63.7 [59.2, 68.5] | 73.5 [69.0, 77.8] |
| Attention mass | 67.0 [62.5, 71.5] | 87.0 [83.5, 90.2] |

| Comparison (Hit@1) | Δ [95% CI] | p |
| --- | --- | --- |
| attention vs random | +59.5 pts [+54.5, +64.5] | p = 0.000 (**yes**) |
| attention vs lexical | +1.2 pts [-1.8, +4.5] | p = 0.478 (no) |
| attention vs citation | +3.2 pts [-0.5, +7.0] | p = 0.095 (no) |
| citation vs random | +56.2 pts [+51.2, +61.3] | p = 0.000 (**yes**) |

Attention Hit@1 on correct answers: 83.7 [76.0, 90.4] (n = 104)

Attention Hit@1 on wrong answers: 61.1 [55.4, 66.6] (n = 296)

## 3. Attribution - two_stage_structure_ctx (n = 448 answers with a gold line in context; mean 21.5 candidate lines)

| Method | Hit@1 | Hit@3 (citation: any cited line correct) |
| --- | --- | --- |
| Random line | 6.5 [4.2, 8.9] | 20.8 [17.0, 24.6] |
| Number string match | 75.0 [71.0, 79.0] | 89.1 [86.2, 92.0] |
| Model's own citation | 70.1 [65.8, 74.3] | 83.3 [79.7, 86.6] |
| Attention mass | 79.5 [75.7, 83.3] | 92.4 [90.0, 94.9] |

| Comparison (Hit@1) | Δ [95% CI] | p |
| --- | --- | --- |
| attention vs random | +73.0 pts [+68.8, +77.2] | p = 0.000 (**yes**) |
| attention vs lexical | +4.5 pts [+1.3, +7.6] | p = 0.005 (**yes**) |
| attention vs citation | +9.4 pts [+5.4, +13.6] | p = 0.000 (**yes**) |
| citation vs random | +63.6 pts [+58.9, +68.3] | p = 0.000 (**yes**) |

Attention Hit@1 on correct answers: 88.1 [82.1, 93.3] (n = 134)

Attention Hit@1 on wrong answers: 75.8 [71.0, 80.6] (n = 314)

## 3. Attribution - oracle (n = 498 answers with a gold line in context; mean 30.4 candidate lines)

| Method | Hit@1 | Hit@3 (citation: any cited line correct) |
| --- | --- | --- |
| Random line | 7.2 [5.0, 9.6] | 19.9 [16.5, 23.3] |
| Number string match | 76.9 [73.3, 80.5] | 86.3 [83.3, 89.4] |
| Model's own citation | 77.5 [73.9, 81.1] | 88.2 [85.1, 91.0] |
| Attention mass | 84.3 [81.1, 87.6] | 95.4 [93.4, 97.2] |

| Comparison (Hit@1) | Δ [95% CI] | p |
| --- | --- | --- |
| attention vs random | +77.1 pts [+73.1, +80.9] | p = 0.000 (**yes**) |
| attention vs lexical | +7.4 pts [+4.0, +10.8] | p = 0.000 (**yes**) |
| attention vs citation | +6.8 pts [+3.2, +10.4] | p = 0.000 (**yes**) |
| citation vs random | +70.3 pts [+65.9, +74.5] | p = 0.000 (**yes**) |

Attention Hit@1 on correct answers: 91.0 [86.7, 94.7] (n = 188)

Attention Hit@1 on wrong answers: 80.3 [75.8, 84.8] (n = 310)
