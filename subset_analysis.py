"""Split generation results by whether the question already contains the numbers it needs.

T^2-RAGBench's reformulated questions sometimes state the operands (e.g. "rent was $205M
and $216M ..."), so the LLM can answer without any retrieval. Those questions do not
test retrieval. This script reports Number Match separately for:
  needs_context    at least one operand of the gold FinQA program is NOT in the question
  self_contained   every operand of the gold program already appears in the question

Writes results/poster_tables_subset.md

Example (PowerShell):
  python subset_analysis.py
"""
from __future__ import annotations

import re
from pathlib import Path

from analyze import GEN, boot_ci, fmt, fmt_test, paired_test
from common import numbers_in, read_jsonl


def program_operands(program: str) -> set[float]:
    """Numbers used by a FinQA program, e.g. 'subtract(5829, 5735), divide(#0, 5735)'.
    Skips step references (#0) and constants (const_100)."""
    vals = set()
    for m in re.finditer(r"(?<![#\w.])-?\d+(?:\.\d+)?", program):
        v = abs(float(m.group(0)))
        if v not in (0.0, 1.0, 100.0, 1000.0):
            vals.add(v)
    return vals


def needs_context(question: str, program: str) -> bool:
    ops = program_operands(program)
    if not ops:                      # yes/no or constant-only programs: count as needing context
        return True
    in_q = {abs(v) for v in numbers_in(question)}
    return not ops <= in_q


def main():
    rows = read_jsonl(Path("runs/generation.jsonl"))
    by = {}
    for r in rows:
        by.setdefault(r["setting"], {})[r["qid"]] = r
    qids = sorted(next(iter(by.values())))
    first = next(iter(by.values()))
    group = {q: ("needs_context" if needs_context(first[q]["question"], first[q]["program"])
                 else "self_contained") for q in qids}
    n_need = sum(g == "needs_context" for g in group.values())

    md = ["# Generation results split by question type", "",
          f"Questions: {len(qids)} total, {n_need} need context, "
          f"{len(qids) - n_need} already contain every number the answer uses.", "",
          "| Setting | Number Match: needs context | Number Match: self-contained | All |",
          "| --- | --- | --- | --- |"]
    for s, lab in GEN:
        if s not in by:
            continue
        cells = []
        for g in ("needs_context", "self_contained", None):
            vals = [by[s][q]["number_match"] for q in qids if g is None or group[q] == g]
            cells.append(f"{fmt(*boot_ci(vals))} (n={len(vals)})")
        md.append(f"| {lab.replace(chr(10), ' ')} | " + " | ".join(cells) + " |")

    md += ["", "**Paired tests on needs-context questions (Number Match)**", "",
           "| Comparison | Δ [95% CI] | p |", "| --- | --- | --- |"]
    need = [q for q in qids if group[q] == "needs_context"]
    for a, b in [("closed_book", "dense_fixed"), ("dense_fixed", "two_stage_fixed"),
                 ("two_stage_fixed", "two_stage_structure"), ("dense_fixed", "two_stage_structure"),
                 ("two_stage_structure", "oracle"), ("two_stage_structure", "two_stage_structure_ctx"),
                 ("two_stage_fixed", "two_stage_structure_ctx"), ("dense_fixed", "two_stage_structure_ctx"),
                 ("two_stage_fixed", "two_stage_fixed_ctx"), ("two_stage_fixed_ctx", "two_stage_structure_ctx")]:
        if a in by and b in by:
            t = paired_test([by[a][q]["number_match"] for q in need], [by[b][q]["number_match"] for q in need])
            md.append(fmt_test(f"{dict(GEN)[b]} vs {dict(GEN)[a]}".replace("\n", " "), t))

    out = Path("results")
    out.mkdir(exist_ok=True)
    (out / "poster_tables_subset.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
