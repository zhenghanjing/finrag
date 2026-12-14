"""Step 2 - End-to-end generation, Number Match and number-grounding faithfulness.

Settings (same context budget for every retrieval setting):
  closed_book          no context (what the LLM "knows")
  dense_fixed          dense top-k over fixed 512-char chunks   = standard single-stage RAG
  two_stage_fixed      hybrid RRF + reranker over fixed chunks
  two_stage_structure  hybrid RRF + reranker over structure-aware chunks  (full pipeline)
  oracle               the gold report page, every row/sentence (upper bound)

The LLM must end with:  Answer / Calculation / Evidence  lines.
  Number Match   = Answer equals FinQA's executed answer (1% tolerance, % scaling, rounding)
  Grounding      = share of numbers in the Calculation line that occur in the context
                   (deterministic faithfulness proxy: did the figures come from the context?)
  Citation P/R   = Evidence ids vs FinQA gold_inds (structure / oracle settings only)

Needs runs/retrieval_fixed.jsonl and runs/retrieval_structure.jsonl from retrieve.py.

Example (PowerShell):
  python generate.py --n-queries 200
"""
from __future__ import annotations

import argparse
import csv
import re
import time
from pathlib import Path

import numpy as np

from common import (Doc, Query, answer_match, budget_context, build_chunks, load_doc_meta,
                    load_finqa, numbers_in, read_jsonl, write_jsonl)

SETTINGS = ["closed_book", "dense_fixed", "two_stage_fixed", "two_stage_structure", "oracle",
            "two_stage_fixed_ctx", "two_stage_structure_ctx"]
DEFAULT_SETTINGS = SETTINGS[:5]
RETRIEVAL_OF = {"dense_fixed": ("dense", "fixed"),
                "two_stage_fixed": ("two_stage", "fixed"),
                "two_stage_structure": ("two_stage", "structure"),
                "two_stage_fixed_ctx": ("two_stage", "fixed_ctx"),
                "two_stage_structure_ctx": ("two_stage", "structure_ctx")}

SYSTEM = ("You are a careful financial analyst. Answer the question using only the provided "
          "context from a company's annual report. Figures in tables are often in millions.")

INSTRUCTIONS = (
    "Think step by step briefly. Then finish with exactly these three lines:\n"
    "Answer: <final number only, e.g. 94 or -4.4%>\n"
    "Calculation: <arithmetic using numbers copied from the context, e.g. (5829 - 5735) / 5735>\n"
    "Evidence: <comma-separated ids of the lines you used, e.g. D1.table_2, D1.text_4>"
)


# --------------------------------------------------------------------------- #
# Context rendering
# --------------------------------------------------------------------------- #
def render_context(chunks, docs: dict[str, Doc], unit_level: bool, doc_header: bool = False):
    """Group chunks by document (in rank order). unit_level=True prints one labelled
    line per table row / sentence, so the model can cite them and we can attribute."""
    doc_order, by_doc = [], {}
    for c in chunks:
        if c.doc_id not in by_doc:
            doc_order.append(c.doc_id)
            by_doc[c.doc_id] = []
        by_doc[c.doc_id].append(c)

    lines, units = [], []
    for k, did in enumerate(doc_order, start=1):
        lines.append(f"=== Document D{k}: {docs[did].label} ===" if doc_header else f"=== Document D{k} ===")
        if unit_level:
            wanted = {u for c in by_doc[did] for u in c.units}
            for u in docs[did].all_units():          # natural reading order
                if u in wanted:
                    label = f"D{k}.{u}"
                    line = f"[{label}] {docs[did].unit_text(u)}"
                    lines.append(line)
                    units.append({"label": label, "doc": did, "unit": u, "line": line})
        else:
            for j, c in enumerate(by_doc[did], start=1):
                lines.append(f"[D{k}.c{j}] {c.text}")
    return "\n".join(lines), units, {did: f"D{k}" for k, did in enumerate(doc_order, start=1)}


def build_messages(question: str, context: str | None):
    if context is None:
        user = f"Question: {question}\n\n{INSTRUCTIONS.replace('ids of the lines you used', 'write none')}"
    else:
        user = f"Context:\n{context}\n\nQuestion: {question}\n\n{INSTRUCTIONS}"
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def parse_output(text: str) -> dict:
    def last(field):
        hits = re.findall(rf"^\s*\**{field}\**\s*:\s*(.+)$", text, flags=re.I | re.M)
        return hits[-1].strip() if hits else ""
    ans = last("Answer")
    if not ans:                                       # fall back to the last number in the text
        nums = re.findall(r"-?\d[\d,]*\.?\d*%?", text)
        ans = nums[-1] if nums else ""
    return {"answer": ans, "calculation": last("Calculation"), "evidence": last("Evidence")}


TRIVIAL = {0.0, 1.0, 2.0, 100.0, 1000.0}


def grounding(calc: str, context: str) -> float:
    used = [v for v in numbers_in(calc) if v not in TRIVIAL]
    if not used:
        return float("nan")
    ctx = set(numbers_in(context))
    return sum(v in ctx for v in used) / len(used)


def citation_scores(evidence: str, q: Query, doc_labels: dict[str, str]) -> tuple[float, float]:
    cited = {e.strip().strip("[]").replace(" ", "") for e in re.split(r"[,;]", evidence) if e.strip()}
    cited = {c for c in cited if "." in c}
    lab = doc_labels.get(q.gold_doc)
    gold = {f"{lab}.{u}" for u in q.gold_units} if lab else set()
    if not gold:
        return float("nan"), float("nan")
    prec = len(cited & gold) / len(cited) if cited else 0.0
    rec = len(cited & gold) / len(gold)
    return prec, rec


# --------------------------------------------------------------------------- #
# LLM backends
# --------------------------------------------------------------------------- #
class HFGenerator:
    def __init__(self, model_name: str, max_new_tokens: int, batch: int):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.tok.padding_side = "left"
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name, torch_dtype=torch.bfloat16, attn_implementation="sdpa").to(self.device)
        self.model.eval()
        self.max_new_tokens, self.batch = max_new_tokens, batch

    def prompt_text(self, messages) -> str:
        return self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    def generate(self, prompts: list[str]) -> list[str]:
        outs = []
        for i in range(0, len(prompts), self.batch):
            enc = self.tok(prompts[i:i + self.batch], return_tensors="pt", padding=True,
                           add_special_tokens=False).to(self.device)
            with self.torch.no_grad():
                gen = self.model.generate(**enc, max_new_tokens=self.max_new_tokens, do_sample=False,
                                          temperature=None, top_p=None, top_k=None,
                                          pad_token_id=self.tok.pad_token_id)
            outs += self.tok.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
        return outs


class MockGenerator:
    """Offline stand-in used only to test the pipeline: echoes the gold answer."""
    def __init__(self, gold_by_prompt):
        self.gold = gold_by_prompt

    def prompt_text(self, messages) -> str:
        return f"<|system|>{messages[0]['content']}\n<|user|>{messages[1]['content']}\n<|assistant|>"

    def generate(self, prompts):
        return [self.gold(p) for p in prompts]


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--run-dir", default="runs")
    ap.add_argument("--settings", nargs="+", default=DEFAULT_SETTINGS, choices=SETTINGS,
                    help="settings to (re)generate; rows of other settings in generation.jsonl are kept")
    ap.add_argument("--overwrite", action="store_true", help="discard rows of settings not re-run")
    ap.add_argument("--n-queries", type=int, default=200, help="subsample of the retrieval queries")
    ap.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct", help="'mock' = offline test")
    ap.add_argument("--budget-chars", type=int, default=3000)
    ap.add_argument("--max-new-tokens", type=int, default=512)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    run = Path(args.run_dir)
    docs, queries = load_finqa(Path(args.data_dir))
    load_doc_meta(docs, run / "doc_meta.json")
    modes = ["fixed", "structure"] + [RETRIEVAL_OF[s][1] for s in args.settings
                                      if s in RETRIEVAL_OF and RETRIEVAL_OF[s][1].endswith("_ctx")]
    ret = {}
    for m in modes:
        f = run / f"retrieval_{m}.jsonl"
        if not f.exists():
            raise SystemExit(f"{f} not found - run: python retrieve.py --chunking {m} --n-queries 0")
        ret[m] = {r["qid"]: r for r in read_jsonl(f)}
    common_ids = sorted(set(ret["fixed"]) & set(ret["structure"]))
    rng = np.random.default_rng(args.seed)
    if args.n_queries and args.n_queries < len(common_ids):
        common_ids = sorted(rng.choice(common_ids, size=args.n_queries, replace=False).tolist())
    qmap = {q.qid: q for q in queries}
    sel = []
    for qid in common_ids:
        q = qmap[qid]
        q.question = ret["structure"][qid]["question"]     # same question text as retrieval
        sel.append(q)
    print(f"[gen] {len(sel)} queries x {len(args.settings)} settings")

    chunk_maps = {m: {c.cid: c for c in build_chunks(docs, m)} for m in modes}

    jobs = []
    for q in sel:
        for s in args.settings:
            if s == "closed_book":
                ctx, units, labels = None, [], {}
            elif s == "oracle":
                ctx, units, labels = render_context(
                    [c for c in chunk_maps["structure"].values() if c.doc_id == q.gold_doc], docs, True)
            else:
                retr, chunking = RETRIEVAL_OF[s]
                rec = ret[chunking][q.qid]
                if retr not in rec:
                    raise SystemExit(f"{retr} missing in retrieval_{chunking}.jsonl - rerun retrieve.py with a reranker")
                ranked = [chunk_maps[chunking][cid] for cid in rec[retr]["top"]]
                ctx, units, labels = render_context(budget_context(ranked, args.budget_chars), docs,
                                                    unit_level=chunking.startswith("structure"),
                                                    doc_header=chunking.endswith("_ctx"))
            jobs.append({"q": q, "setting": s, "context": ctx, "units": units, "labels": labels})

    if args.model == "mock":
        def gold_text(prompt):
            j = next(j for j in jobs if j["prompt"] == prompt)
            q = j["q"]
            ev = ", ".join(f"{j['labels'].get(q.gold_doc, 'D1')}.{u}" for u in q.gold_units)
            nums = re.findall(r"\d[\d,]*\.?\d*", q.program)
            return f"Reasoning...\nAnswer: {q.answer_str or q.answer}\nCalculation: {' - '.join(nums)}\nEvidence: {ev}"
        gen = MockGenerator(gold_text)
    else:
        gen = HFGenerator(args.model, args.max_new_tokens, args.batch)

    for j in jobs:
        j["prompt"] = gen.prompt_text(build_messages(j["q"].question, j["context"]))
    t = time.time()
    outputs = gen.generate([j["prompt"] for j in jobs])
    print(f"[gen] {len(jobs)} generations in {time.time() - t:.0f}s")

    rows = []
    for j, out in zip(jobs, outputs):
        q, p = j["q"], parse_output(out)
        prec, rec = (citation_scores(p["evidence"], q, j["labels"])
                     if j["units"] else (float("nan"), float("nan")))
        gold_lab = j["labels"].get(q.gold_doc)
        gold_in_ctx = [u["label"] for u in j["units"] if gold_lab and u["label"] in
                       {f"{gold_lab}.{g}" for g in q.gold_units}]
        rows.append({
            "qid": q.qid, "setting": j["setting"], "question": q.question,
            "gold_answer": q.answer, "gold_answer_str": q.answer_str, "program": q.program,
            "gold_doc": q.gold_doc, "gold_units": q.gold_units, "gold_labels_in_context": gold_in_ctx,
            "pred": p["answer"], "calculation": p["calculation"], "evidence": p["evidence"],
            "number_match": float(answer_match(p["answer"], q.answer, q.answer_str)),
            "grounding": grounding(p["calculation"], j["context"]) if j["context"] else float("nan"),
            "cite_precision": prec, "cite_recall": rec,
            "prompt": j["prompt"], "output": out, "context_units": j["units"],
        })
    path = run / "generation.jsonl"
    if path.exists() and not args.overwrite:            # keep other settings' rows (same questions)
        keep_ids = {q.qid for q in sel}
        old = [r for r in read_jsonl(path) if r["setting"] not in args.settings and r["qid"] in keep_ids]
        if old:
            print(f"[gen] kept {len(old)} existing rows of settings "
                  f"{sorted({r['setting'] for r in old})}")
        rows = old + rows
    write_jsonl(path, rows)

    summary = []
    for s in [x for x in SETTINGS if any(r["setting"] == x for r in rows)]:
        rs = [r for r in rows if r["setting"] == s]
        row = {"setting": s, "n": len(rs)}
        for k in ("number_match", "grounding", "cite_precision", "cite_recall"):
            vals = [r[k] for r in rs if r[k] == r[k]]          # drop NaN
            row[k] = float(np.mean(vals)) if vals else float("nan")
        summary.append(row)
        print(f"  {s:20s} " + "  ".join(f"{k}={v:.3f}" for k, v in row.items() if k not in ("setting", "n")))
    with (run / "generation_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    print(f"[done] wrote {run / 'generation_summary.csv'}")


if __name__ == "__main__":
    main()
