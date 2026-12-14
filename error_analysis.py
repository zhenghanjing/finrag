"""Experiment A - Error analysis of wrong answers (CPU only, no model needed).

Every wrong answer is put in exactly one category, checked in this order:

  no_answer        the model gave no parsable number
  calc_slip        the model's own Calculation line evaluates to the correct answer,
                   but the Answer it wrote is wrong (arithmetic slip)
  retrieval_miss   none of the gold rows/sentences reached the context
  partial_evidence some, but not all, gold rows/sentences reached the context
  wrong_source     all gold lines were in context, but the model took a figure that only
                   appears in ANOTHER document (e.g. the next year's report)
  wrong_formula    the model used every gold operand, but combined them wrongly
                   (wrong direction, wrong base, missing x100 ...)
  wrong_operands   evidence was complete, the model picked the wrong figures anyway

Unit-level settings (two_stage_structure, two_stage_structure_ctx, oracle) get the full
breakdown. Chunk-level settings (dense_fixed, two_stage_fixed) get the coarse one
(miss / partial / evidence complete) from runs/retrieval_fixed.jsonl.

By default only questions that need the report are analysed (same 467 as the poster).

Writes results/error_analysis.md and results/error_analysis.csv

Example (PowerShell):
  python error_analysis.py
"""
from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from pathlib import Path

from common import answer_match, numbers_in, parse_number, read_jsonl
from subset_analysis import needs_context, program_operands

UNIT_SETTINGS = ["two_stage_structure", "two_stage_structure_ctx", "oracle"]
CHUNK_SETTINGS = {"dense_fixed": ("dense", "fixed"), "two_stage_fixed": ("two_stage", "fixed"),
                  "two_stage_fixed_ctx": ("two_stage", "fixed_ctx")}
CATS = ["no_answer", "calc_slip", "retrieval_miss", "partial_evidence", "wrong_source",
        "wrong_formula", "wrong_operands"]
CAT_LABEL = {
    "no_answer": "No parsable answer",
    "calc_slip": "Arithmetic slip (own formula was right)",
    "retrieval_miss": "Retrieval miss (no gold line in context)",
    "partial_evidence": "Partial evidence (some gold lines missing)",
    "wrong_source": "Wrong source (figure from another report)",
    "wrong_formula": "Wrong formula (right figures, wrong operation)",
    "wrong_operands": "Wrong figures picked from complete evidence",
    "evidence_complete": "Evidence complete, answer wrong",
}
TRIVIAL = {0.0, 1.0, 2.0, 100.0, 1000.0}


def safe_eval(expr: str) -> float | None:
    """Evaluate the model's Calculation line, e.g. '(5829 - 5735) / 5735 * 100'."""
    if not expr:
        return None
    e = expr.lower().replace("×", "*").replace("x", "*").replace("÷", "/").replace("−", "-")
    e = re.sub(r"(?<=\d),(?=\d{3})", "", e)
    e = e.replace("$", "").replace("%", "")
    e = e.split("=")[0]
    if not re.fullmatch(r"[\d\s.+\-*/()]+", e) or not re.search(r"\d", e):
        return None
    try:
        v = eval(e, {"__builtins__": {}}, {})  # noqa: S307 - characters restricted above
        return float(v)
    except Exception:  # noqa: BLE001
        return None


def used_numbers(calc: str) -> set[float]:
    return {abs(v) for v in numbers_in(calc) if abs(v) not in TRIVIAL}


def classify_unit(r: dict) -> str:
    if parse_number(r["pred"]) is None and not str(r["pred"]).strip().lower() in ("yes", "no"):
        return "no_answer"
    v = safe_eval(r["calculation"])
    if v is not None and answer_match(f"{v}", r["gold_answer"], r["gold_answer_str"]):
        return "calc_slip"
    n_gold = len(r["gold_units"])
    n_in = len(r["gold_labels_in_context"])
    if n_in == 0:
        return "retrieval_miss"
    if n_in < n_gold:
        return "partial_evidence"

    gold_doc = r["gold_doc"]
    gold_nums, other_nums = set(), set()
    for u in r["context_units"]:
        nums = {abs(x) for x in numbers_in(u["line"].split("]", 1)[-1])}
        (gold_nums if u["doc"] == gold_doc else other_nums).update(nums)
    used = used_numbers(r["calculation"])
    if any(x in other_nums and x not in gold_nums for x in used):
        return "wrong_source"
    ops = program_operands(r["program"])
    if ops and ops <= used:
        return "wrong_formula"
    return "wrong_operands"


def classify_chunk(r: dict, evr: float | None) -> str:
    if parse_number(r["pred"]) is None and not str(r["pred"]).strip().lower() in ("yes", "no"):
        return "no_answer"
    v = safe_eval(r["calculation"])
    if v is not None and answer_match(f"{v}", r["gold_answer"], r["gold_answer_str"]):
        return "calc_slip"
    if evr is None:
        return "evidence_complete"
    if evr == 0:
        return "retrieval_miss"
    if evr < 1:
        return "partial_evidence"
    return "evidence_complete"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default="runs")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--all-questions", action="store_true",
                    help="include questions whose operands are already in the question")
    ap.add_argument("--examples", type=int, default=2, help="examples per category in the report")
    args = ap.parse_args()
    run, out = Path(args.run_dir), Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    rows = read_jsonl(run / "generation.jsonl")
    if not args.all_questions:
        rows = [r for r in rows if needs_context(r["question"], r["program"])]
    by = {}
    for r in rows:
        by.setdefault(r["setting"], []).append(r)

    evr = {}
    for s, (retr, mode) in CHUNK_SETTINGS.items():
        f = run / f"retrieval_{mode}.jsonl"
        if f.exists() and s in by:
            evr[s] = {x["qid"]: x[retr]["metrics"]["EvR"] for x in read_jsonl(f) if retr in x}

    md = ["# Error analysis", "",
          f"Questions: {'all' if args.all_questions else 'only those that need the report'}. "
          "Each wrong answer is assigned to exactly one category (checked top to bottom).", ""]
    csv_rows, examples = [], {}
    order = [s for s in ["dense_fixed", "two_stage_fixed", "two_stage_fixed_ctx", "two_stage_structure",
                         "two_stage_structure_ctx", "oracle"] if s in by]
    for s in order:
        rs = by[s]
        wrong = [r for r in rs if not r["number_match"]]
        if s in CHUNK_SETTINGS:
            cats = [classify_chunk(r, evr.get(s, {}).get(r["qid"])) for r in wrong]
        else:
            cats = [classify_unit(r) for r in wrong]
        cnt = Counter(cats)
        if not wrong:
            md += [f"## {s}  (n = {len(rs)}): no wrong answers", ""]
            continue
        md += [f"## {s}  (n = {len(rs)}, correct = {len(rs) - len(wrong)} "
               f"({100 * (len(rs) - len(wrong)) / len(rs):.1f}%), wrong = {len(wrong)})", "",
               "| Category | Count | % of wrong answers | % of all questions |", "| --- | --- | --- | --- |"]
        for c in CATS + ["evidence_complete"]:
            if cnt.get(c):
                md.append(f"| {CAT_LABEL[c]} | {cnt[c]} | {100 * cnt[c] / len(wrong):.1f} | "
                          f"{100 * cnt[c] / len(rs):.1f} |")
                csv_rows.append({"setting": s, "category": c, "count": cnt[c],
                                 "pct_of_wrong": round(100 * cnt[c] / len(wrong), 1),
                                 "pct_of_all": round(100 * cnt[c] / len(rs), 1), "n": len(rs)})
        md.append("")
        if s in ("two_stage_structure", "two_stage_structure_ctx"):
            for r, c in zip(wrong, cats):
                examples.setdefault((s, c), []).append(r)

    # retrieval vs reasoning summary for the main pipeline
    if "two_stage_structure" in by and any(not r["number_match"] for r in by["two_stage_structure"]):
        c = Counter(classify_unit(r) for r in by["two_stage_structure"] if not r["number_match"])
        retr = c["retrieval_miss"] + c["partial_evidence"] + c["wrong_source"]
        reas = c["calc_slip"] + c["wrong_formula"] + c["wrong_operands"]
        tot = sum(c.values())
        md += ["## Summary: retrieval vs reasoning (two_stage_structure)", "",
               f"- Retrieval-side errors (miss + partial + wrong source): {retr} of {tot} wrong answers "
               f"({100 * retr / tot:.1f}%)",
               f"- Reasoning-side errors (arithmetic slip + wrong formula + wrong figures): {reas} of {tot} "
               f"({100 * reas / tot:.1f}%)",
               f"- No parsable answer: {c['no_answer']} ({100 * c['no_answer'] / tot:.1f}%)", ""]

    md += ["## Examples", ""]
    for (s, c), rs in sorted(examples.items(), key=lambda kv: CATS.index(kv[0][1])):
        if s != "two_stage_structure":
            continue
        md += [f"### {CAT_LABEL[c]}", ""]
        for r in rs[: args.examples]:
            gold_lines = [u["line"] for u in r["context_units"] if u["label"] in r["gold_labels_in_context"]]
            md += [f"- **Q:** {r['question']}",
                   f"  - gold: {r['gold_answer_str'] or r['gold_answer']} (program: `{r['program']}`) "
                   f"| model: {r['pred']} | calculation: `{r['calculation']}`",
                   f"  - gold lines in context: {len(gold_lines)} of {len(r['gold_units'])}"]
            for g in gold_lines[:2]:
                md.append(f"    - `{g[:160]}`")
        md.append("")

    (out / "error_analysis.md").write_text("\n".join(md), encoding="utf-8")
    with (out / "error_analysis.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["setting", "category", "count", "pct_of_wrong", "pct_of_all", "n"])
        w.writeheader()
        w.writerows(csv_rows)
    print("\n".join(md[: md.index("## Examples")]))
    print(f"[done] wrote {out / 'error_analysis.md'}")


if __name__ == "__main__":
    main()
