# Retrieval hyper-parameter sweep

n = 1147 questions. Values: mean [95% bootstrap CI] in %. Tests: paired bootstrap against the default (k = 60, pool = 50).

## fixed: RRF constant k (hybrid, no reranker)

| k | MRR@3 | Recall@5 | Evidence recall | Gold page in top-50 chunks | Δ MRR@3 vs default |
| --- | --- | --- | --- | --- | --- |
| 10 | 66.3 [63.9, 68.6] | 86.0 [83.9, 87.9] | 64.9 [62.3, 67.5] | 98.3 [97.6, 99.0] | +0.5 pts [-0.2, +1.3], p = 0.129 |
| 30 | 66.0 [63.6, 68.4] | 85.2 [83.1, 87.2] | 64.2 [61.5, 66.8] | 98.4 [97.6, 99.1] | +0.2 pts [+0.0, +0.5], p = 0.019 |
| 60 (default) | 65.7 [63.4, 68.1] | 84.5 [82.4, 86.6] | 63.6 [61.0, 66.2] | 98.6 [97.9, 99.2] | - |
| 100 | 65.8 [63.4, 68.1] | 84.4 [82.3, 86.4] | 63.7 [61.1, 66.2] | 98.4 [97.6, 99.1] | +0.0 pts [-0.1, +0.1], p = 0.900 |

## fixed: reranker candidate pool (RRF k = 60)

Measured reranking time for pool 100: 296 ms per question (cost grows linearly with the pool).

| Pool | MRR@3 | Recall@5 | Evidence recall | Est. ms / question | Δ MRR@3 vs default |
| --- | --- | --- | --- | --- | --- |
| 20 | 69.2 [66.8, 71.5] | 87.8 [85.9, 89.6] | 70.3 [67.8, 72.8] | 59 | +1.5 pts [+0.6, +2.4], p = 0.001 |
| 50 (default) | 67.7 [65.3, 70.1] | 86.3 [84.3, 88.2] | 69.3 [66.8, 71.8] | 148 | - |
| 100 | 66.9 [64.4, 69.3] | 85.3 [83.2, 87.3] | 68.2 [65.7, 70.8] | 296 | -0.8 pts [-1.3, -0.3], p = 0.002 |

## structure: RRF constant k (hybrid, no reranker)

| k | MRR@3 | Recall@5 | Evidence recall | Gold page in top-50 chunks | Δ MRR@3 vs default |
| --- | --- | --- | --- | --- | --- |
| 10 | 69.3 [66.9, 71.7] | 86.1 [84.1, 88.1] | 66.2 [63.8, 68.7] | 97.6 [96.6, 98.4] | +0.9 pts [+0.3, +1.5], p = 0.007 |
| 30 | 68.5 [66.1, 70.9] | 85.5 [83.4, 87.5] | 66.1 [63.7, 68.6] | 97.4 [96.4, 98.3] | +0.1 pts [-0.2, +0.4], p = 0.645 |
| 60 (default) | 68.4 [66.0, 70.8] | 85.7 [83.6, 87.7] | 65.9 [63.4, 68.4] | 97.3 [96.3, 98.2] | - |
| 100 | 68.2 [65.8, 70.6] | 85.9 [83.8, 87.9] | 66.1 [63.6, 68.6] | 97.1 [96.2, 98.1] | -0.2 pts [-0.4, -0.1], p = 0.001 |

## structure: reranker candidate pool (RRF k = 60)

Measured reranking time for pool 100: 331 ms per question (cost grows linearly with the pool).

| Pool | MRR@3 | Recall@5 | Evidence recall | Est. ms / question | Δ MRR@3 vs default |
| --- | --- | --- | --- | --- | --- |
| 20 | 71.2 [68.9, 73.4] | 88.1 [86.2, 89.9] | 69.0 [66.6, 71.3] | 66 | +1.9 pts [+0.9, +2.8], p = 0.000 |
| 50 (default) | 69.3 [66.9, 71.6] | 86.9 [84.9, 88.8] | 68.4 [66.0, 70.7] | 166 | - |
| 100 | 68.0 [65.6, 70.4] | 85.0 [82.9, 87.1] | 66.6 [64.2, 69.0] | 331 | -1.3 pts [-1.9, -0.7], p = 0.000 |
