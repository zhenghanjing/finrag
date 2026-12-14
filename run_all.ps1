# Full pipeline on one RTX 5090. Run from this folder:  .\run_all.ps1
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"

# 1) Retrieval: 3 chunkings x 4 retrievers on all 1,147 FinQA test questions (~15-25 min)
python retrieve.py --chunking doc fixed structure --n-queries 0

# 2) Generation with Qwen2.5-7B-Instruct, 200 questions x 5 settings (~30-60 min)
python generate.py --n-queries 200

# 3) Attribution: attention vs citation vs number-match vs random (~5-10 min)
python attribute.py

# 4) Tables with bootstrap CIs + poster figures -> results\
python analyze.py
