"""Step 3 - RQ2: can we trace generated figures back to the right table row / sentence?

For every generation whose context is unit-level (two_stage_structure, oracle) and
contains at least one FinQA gold row/sentence, we rank the context lines with four
attribution methods and check the top-ranked line against FinQA gold_inds:

  attention  attention mass from the generated figure tokens (Calculation line) to each
             context line, summed over heads and the upper half of the layers
  citation   the ids the model itself wrote on its "Evidence:" line
  lexical    the line sharing the most numbers with the Calculation line (string match)
  random     uniform random line (chance level)

Metrics: Hit@1 (top line is a gold line), Hit@3, and for citation also precision.

Example (PowerShell):
  python attribute.py --max-items 200
"""
from __future__ import annotations

import argparse
import csv
import random
import re
from pathlib import Path

import numpy as np

from common import numbers_in, read_jsonl, write_jsonl

UNIT_SETTINGS = ("two_stage_structure", "oracle", "two_stage_structure_ctx")


# --------------------------------------------------------------------------- #
# Pure-python pieces (unit-tested without a GPU)
# --------------------------------------------------------------------------- #
def unit_char_spans(prompt: str, units: list[dict]) -> list[tuple[int, int]]:
    """Locate each '[D1.table_3] ...' line inside the prompt, in order."""
    spans, pos = [], 0
    for u in units:
        i = prompt.find(u["line"], pos)
        if i < 0:
            i = prompt.find(u["line"])
        if i < 0:
            spans.append((-1, -1))
            continue
        spans.append((i, i + len(u["line"])))
        pos = i + len(u["line"])
    return spans


def chars_to_tokens(offsets: list[tuple[int, int]], span: tuple[int, int]) -> list[int]:
    a, b = span
    if a < 0:
        return []
    return [t for t, (s, e) in enumerate(offsets) if s < b and e > a and e > s]


def figure_char_span(output: str, base: int) -> tuple[int, int]:
    """Char span (in prompt+output) of the generated figures we attribute:
    the Calculation line, else the Answer line, else the whole output."""
    for field in ("Calculation", "Answer"):
        hits = list(re.finditer(rf"^\s*\**{field}\**\s*:(.*)$", output, flags=re.I | re.M))
        if hits and re.search(r"\d", hits[-1].group(1)):
            m = hits[-1]
            return base + m.start(1), base + m.end(1)
    return base, base + len(output)


def query_positions(offsets, full_text: str, span: tuple[int, int]) -> list[int]:
    """Tokens inside the figure span that contain a digit (the numbers themselves)."""
    toks = chars_to_tokens(offsets, span)
    digit = [t for t in toks if re.search(r"\d", full_text[offsets[t][0]:offsets[t][1]])]
    return digit or toks


def rank_from_scores(labels: list[str], scores: list[float]) -> list[str]:
    order = np.argsort(-np.asarray(scores, dtype=float), kind="stable")
    return [labels[i] for i in order]


def lexical_scores(calc: str, units: list[dict]) -> list[float]:
    used = {v for v in numbers_in(calc) if v not in (0.0, 1.0, 2.0, 100.0)}
    return [len(used & set(numbers_in(u["line"].split("]", 1)[-1]))) for u in units]


def parse_cited(evidence: str) -> list[str]:
    return [e.strip().strip("[]").replace(" ", "") for e in re.split(r"[,;]", evidence) if "." in e]


def hit_at(ranked: list[str], gold: set[str], k: int) -> float:
    return float(any(r in gold for r in ranked[:k]))


# --------------------------------------------------------------------------- #
# Attention extraction (GPU)
# --------------------------------------------------------------------------- #
class AttentionScorer:
    def __init__(self, model_name: str, layer_frac: float):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name, torch_dtype=torch.bfloat16,
            attn_implementation="eager").to(self.device)   # eager is required to return attentions
        self.model.eval()
        n = self.model.config.num_hidden_layers
        self.layers = list(range(int(n * (1 - layer_frac)), n))

    def unit_scores(self, prompt: str, output: str, units: list[dict]):
        full = prompt + output
        enc = self.tok(full, return_offsets_mapping=True, add_special_tokens=False)
        offsets = [tuple(o) for o in enc["offset_mapping"]]
        qpos = query_positions(offsets, full, figure_char_span(output, len(prompt)))
        spans = [chars_to_tokens(offsets, s) for s in unit_char_spans(prompt, units)]
        ids = self.torch.tensor([enc["input_ids"]], device=self.device)
        with self.torch.no_grad():
            att = self.model(ids, output_attentions=True).attentions
        mass = None
        for l in self.layers:
            a = att[l][0, :, qpos, :].float().mean(0).sum(0)        # heads-avg, summed over figure tokens
            mass = a if mass is None else mass + a
        mass = mass.cpu().numpy()
        del att
        if self.device == "cuda":
            self.torch.cuda.empty_cache()
        return [float(mass[s].sum()) if s else 0.0 for s in spans]


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default="runs")
    ap.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct", help="must be the generator model")
    ap.add_argument("--settings", nargs="+", default=list(UNIT_SETTINGS),
                    help="settings to (re)score; rows of other settings in attribution.jsonl are kept")
    ap.add_argument("--max-items", type=int, default=0, help="0 = all eligible generations")
    ap.add_argument("--layer-frac", type=float, default=0.5, help="use the top fraction of layers")
    ap.add_argument("--no-attention", action="store_true", help="skip the GPU method (testing)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    run = Path(args.run_dir)
    rows = [r for r in read_jsonl(run / "generation.jsonl")
            if r["setting"] in args.settings and r["gold_labels_in_context"] and r["context_units"]]
    if args.max_items:
        rows = rows[: args.max_items]
    print(f"[attr] {len(rows)} eligible generations (gold line present in context)")

    scorer = None if args.no_attention else AttentionScorer(args.model, args.layer_frac)
    rng = random.Random(args.seed)
    out = []
    for i, r in enumerate(rows):
        units = r["context_units"]
        labels = [u["label"] for u in units]
        gold = set(r["gold_labels_in_context"])
        rec = {"qid": r["qid"], "setting": r["setting"], "n_lines": len(labels),
               "gold": sorted(gold), "number_match": r["number_match"]}

        rand = labels[:]
        rng.shuffle(rand)
        rec["random_hit1"], rec["random_hit3"] = hit_at(rand, gold, 1), hit_at(rand, gold, 3)

        lex = rank_from_scores(labels, lexical_scores(r["calculation"], units))
        rec["lexical_top3"] = lex[:3]
        rec["lexical_hit1"], rec["lexical_hit3"] = hit_at(lex, gold, 1), hit_at(lex, gold, 3)

        cited = [c for c in parse_cited(r["evidence"]) if c in labels]
        rec["citation"] = cited
        rec["citation_hit1"] = hit_at(cited, gold, 1)
        rec["citation_hit_any"] = float(bool(set(cited) & gold))
        rec["citation_precision"] = len(set(cited) & gold) / len(set(cited)) if cited else 0.0

        if scorer is not None:
            att = rank_from_scores(labels, scorer.unit_scores(r["prompt"], r["output"], units))
            rec["attention_top3"] = att[:3]
            rec["attention_hit1"], rec["attention_hit3"] = hit_at(att, gold, 1), hit_at(att, gold, 3)
        out.append(rec)
        if (i + 1) % 25 == 0:
            print(f"[attr] {i + 1}/{len(rows)}")

    path = run / "attribution.jsonl"
    done = {r["setting"] for r in out}
    if path.exists():                                   # keep settings not re-scored this time
        old = [r for r in read_jsonl(path) if r["setting"] not in done]
        out = old + out
    write_jsonl(path, out)
    methods = ["random", "lexical", "citation", "attention"]
    summary = []
    for s in [x for x in UNIT_SETTINGS if any(r["setting"] == x for r in out)]:
        rs = [x for x in out if x["setting"] == s]
        if not rs:
            continue
        for m in methods:
            if not all(f"{m}_hit1" in x for x in rs):
                continue
            row = {"setting": s, "method": m, "n": len(rs),
                   "hit@1": float(np.mean([x[f"{m}_hit1"] for x in rs]))}
            row["hit@3"] = (float(np.mean([x[f"{m}_hit3"] for x in rs])) if f"{m}_hit3" in rs[0]
                            else float(np.mean([x["citation_hit_any"] for x in rs])))
            summary.append(row)
            print(f"  {s:20s} {m:9s} hit@1={row['hit@1']:.3f}  hit@3={row['hit@3']:.3f}  (n={len(rs)})")
    with (run / "attribution_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["setting", "method", "n", "hit@1", "hit@3"])
        w.writeheader()
        w.writerows(summary)
    print(f"[done] wrote {run / 'attribution_summary.csv'}  (citation hit@3 = any cited line is gold)")


if __name__ == "__main__":
    main()
