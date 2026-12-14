# Generation results split by question type

Questions: 500 total, 467 need context, 33 already contain every number the answer uses.

| Setting | Number Match: needs context | Number Match: self-contained | All |
| --- | --- | --- | --- |
| No retrieval | 2.8 [1.3, 4.3] (n=467) | 66.7 [51.5, 81.8] (n=33) | 7.0 [4.8, 9.4] (n=500) |
| Single-stage RAG (dense, fixed) | 16.1 [12.8, 19.5] (n=467) | 63.6 [45.5, 78.8] (n=33) | 19.2 [15.8, 22.8] (n=500) |
| Two-stage (fixed chunks) | 21.8 [18.2, 25.7] (n=467) | 51.5 [36.4, 69.7] (n=33) | 23.8 [20.2, 27.6] (n=500) |
| Two-stage (structure-aware) | 19.7 [16.1, 23.3] (n=467) | 54.5 [36.4, 72.7] (n=33) | 22.0 [18.4, 25.8] (n=500) |
| Two-stage (fixed + context) | 27.6 [23.8, 31.7] (n=467) | 60.6 [45.5, 75.8] (n=33) | 29.8 [26.0, 33.8] (n=500) |
| Two-stage (structure + context) | 26.3 [22.5, 30.2] (n=467) | 51.5 [33.3, 69.7] (n=33) | 28.0 [24.2, 32.0] (n=500) |
| Gold page (upper bound) | 36.0 [31.5, 40.3] (n=467) | 63.6 [45.5, 78.8] (n=33) | 37.8 [33.6, 42.2] (n=500) |

**Paired tests on needs-context questions (Number Match)**

| Comparison | Δ [95% CI] | p |
| --- | --- | --- |
| Single-stage RAG (dense, fixed) vs No retrieval | +13.3 pts [+9.9, +16.9] | p = 0.000 (**yes**) |
| Two-stage (fixed chunks) vs Single-stage RAG (dense, fixed) | +5.8 pts [+2.1, +9.4] | p = 0.001 (**yes**) |
| Two-stage (structure-aware) vs Two-stage (fixed chunks) | -2.1 pts [-6.4, +2.1] | p = 0.341 (no) |
| Two-stage (structure-aware) vs Single-stage RAG (dense, fixed) | +3.6 pts [-0.6, +7.9] | p = 0.095 (no) |
| Gold page (upper bound) vs Two-stage (structure-aware) | +16.3 pts [+11.6, +21.0] | p = 0.000 (**yes**) |
| Two-stage (structure + context) vs Two-stage (structure-aware) | +6.6 pts [+2.6, +10.7] | p = 0.003 (**yes**) |
| Two-stage (structure + context) vs Two-stage (fixed chunks) | +4.5 pts [+0.0, +9.0] | p = 0.055 (no) |
| Two-stage (structure + context) vs Single-stage RAG (dense, fixed) | +10.3 pts [+6.0, +14.6] | p = 0.000 (**yes**) |
| Two-stage (fixed + context) vs Two-stage (fixed chunks) | +5.8 pts [+2.1, +9.6] | p = 0.002 (**yes**) |
| Two-stage (structure + context) vs Two-stage (fixed + context) | -1.3 pts [-5.6, +3.0] | p = 0.585 (no) |