# Three extra experiments for the final report. Run from the finrag folder:  .\run_extra.ps1
# Needs the runs\ folder from the main experiments (retrieval_*.jsonl, generation.jsonl, attribution.jsonl).
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"

# A) Error analysis of the existing results (CPU, seconds)
python error_analysis.py

# B) Structure-aware chunks + company/year + neighbouring rows
python retrieve.py --chunking structure_ctx --n-queries 0                  # ~7 min
python retrieve.py --chunking fixed_ctx --n-queries 0                      # ~5 min (control: metadata only)
python generate.py --n-queries 500 --settings two_stage_fixed_ctx two_stage_structure_ctx   # ~6 min
python attribute.py --settings two_stage_structure_ctx                     # ~5 min, keeps the other settings

# C) RRF k and reranker pool sweep
python sweep.py                                                            # ~15 min

# Refresh all tables (now including B) and the error analysis
python analyze.py
python subset_analysis.py
python error_analysis.py
