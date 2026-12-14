"""Experiment C - Hyper-parameter sweep for the retrieval pipeline.

  (1) RRF constant k in {10, 30, 60, 100}  (hybrid only, no reranker)
      Akarsu et al. (2026) report k = 10 beating the default k = 60.
  (2) Reranker candidate pool in {20, 50, 100}  (RRF k = 60)
      The cross-encoder is run ONCE on the top-100 hybrid candidates; smaller pools reuse
      those scores, so the three pools are compared on identical inputs.

Metrics: MRR@3, Recall@5, Evidence recall (3k-char context), and for (1) the share of
questions whose gold page is among the top-50 chunks (= what the reranker can reach).
Paired bootstrap tests compare each value with the default (k = 60, pool = 50).

Writes results/sweep.md and results/sweep.csv

Example (PowerShell):
  python sweep.py                       # fixed + structure chunking, all 1,147 questions
"""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import numpy as np

from analyze import boot_ci, fmt, paired_test
from common import (attach_t2_questions, budget_context, build_chunks, doc_metrics,
                    docs_from_chunks, evidence_recall, load_doc_meta, load_finqa, sample_queries)
from retrieve import DenseIndex, bm25_tokenize, rrf


def delta_cell(base: list[float], new: list[float]) -> str:
    """'+1.2 pts [-0.4, +2.8], p = 0.150' for new - base on the same questions."""
    d, lo, hi, p = paired_test(base, new)
    return f"{d * 100:+.1f} pts [{lo * 100:+.1f}, {hi * 100:+.1f}], p = {p:.3f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--run-dir", default="runs", help="where retrieve.py cached embeddings")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--chunking", nargs="+", default=["fixed", "structure"])
    ap.add_argument("--ks", nargs="+", type=int, default=[10, 30, 60, 100])
    ap.add_argument("--pools", nargs="+", type=int, default=[20, 50, 100])
    ap.add_argument("--default-k", type=int, default=60)
    ap.add_argument("--default-pool", type=int, default=50)
    ap.add_argument("--n-queries", type=int, default=0)
    ap.add_argument("--query-source", choices=["finqa", "t2"], default="t2")
    ap.add_argument("--dense-model", default="BAAI/bge-m3")
    ap.add_argument("--reranker", default="BAAI/bge-reranker-large", help="'lexical' = test stand-in")
    ap.add_argument("--budget-chars", type=int, default=3000)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--device", default=None)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    run, out = Path(args.run_dir), Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    docs, queries = load_finqa(Path(args.data_dir))
    if args.query_source == "t2":
        try:
            n = attach_t2_questions(queries, docs)
            print(f"[data] T2-RAGBench questions attached to {n}/{len(queries)} queries")
        except Exception as e:  # noqa: BLE001
            print(f"[data] T2-RAGBench unavailable ({type(e).__name__}); using FinQA questions")
    load_doc_meta(docs, run / "doc_meta.json")
    queries = sample_queries(queries, args.n_queries, args.seed)
    qtexts = [q.question for q in queries]
    pool_max = max(args.pools)

    if args.reranker == "lexical":
        class _Lex:
            def predict(self, pairs, **_):
                return [len(set(bm25_tokenize(a)) & set(bm25_tokenize(b))) for a, b in pairs]
        reranker = _Lex()
    else:
        from sentence_transformers import CrossEncoder
        reranker = CrossEncoder(args.reranker, max_length=512, device=args.device)

    from rank_bm25 import BM25Okapi
    md = ["# Retrieval hyper-parameter sweep", "",
          f"n = {len(queries)} questions. Values: mean [95% bootstrap CI] in %. "
          f"Tests: paired bootstrap against the default (k = {args.default_k}, pool = {args.default_pool}).", ""]
    csv_rows = []

    for mode in args.chunking:
        chunks = build_chunks(docs, mode)
        texts = [c.text for c in chunks]
        print(f"\n=== chunking={mode}: {len(chunks)} chunks ===")
        t = time.time()
        bm25 = BM25Okapi([bm25_tokenize(x) for x in texts])
        bm25_lists = []
        for qt in qtexts:
            s = bm25.get_scores(bm25_tokenize(qt))
            idx = np.argpartition(-s, kth=min(200, len(s) - 1))[:200]
            bm25_lists.append(idx[np.argsort(-s[idx])])
        print(f"[bm25] {time.time() - t:.0f}s")
        tag = args.dense_model.replace("/", "_")
        dense = DenseIndex(args.dense_model, texts, run / "cache" / f"emb_{tag}_{mode}.npy",
                           args.batch, args.device)
        dense_lists = dense.search_all(qtexts, 200)

        # ---- (1) RRF k ----
        per_k = {}
        for k in args.ks:
            vals = {"MRR@3": [], "R@5": [], "EvR": [], "Pool50": []}
            for qi, q in enumerate(queries):
                ranked = [chunks[i] for i in rrf([bm25_lists[qi], dense_lists[qi]], k, 200)]
                m = doc_metrics(docs_from_chunks(ranked), q.gold_doc)
                vals["MRR@3"].append(m["MRR@3"])
                vals["R@5"].append(m["R@5"])
                vals["EvR"].append(evidence_recall(budget_context(ranked, args.budget_chars), q))
                vals["Pool50"].append(float(q.gold_doc in {c.doc_id for c in ranked[:50]}))
            per_k[k] = vals
            print(f"  RRF k={k:<4d} " + "  ".join(f"{n}={np.nanmean(v):.3f}" for n, v in vals.items()))

        md += [f"## {mode}: RRF constant k (hybrid, no reranker)", "",
               "| k | MRR@3 | Recall@5 | Evidence recall | Gold page in top-50 chunks | Δ MRR@3 vs default |",
               "| --- | --- | --- | --- | --- | --- |"]
        base = per_k.get(args.default_k)
        for k, v in per_k.items():
            cells = [fmt(*boot_ci(v[n])) for n in ("MRR@3", "R@5", "EvR", "Pool50")]
            test = "-" if base is None or k == args.default_k else delta_cell(base["MRR@3"], v["MRR@3"])
            md.append(f"| {k}{' (default)' if k == args.default_k else ''} | " + " | ".join(cells) + f" | {test} |")
            csv_rows.append({"chunking": mode, "sweep": "rrf_k", "value": k,
                             **{n: float(np.nanmean(x)) for n, x in v.items()}})
        md.append("")

        # ---- (2) reranker pool ----
        t = time.time()
        hyb = [rrf([bm25_lists[qi], dense_lists[qi]], args.default_k, 200) for qi in range(len(queries))]
        scores = []
        for qi, q in enumerate(queries):
            cand = hyb[qi][:pool_max]
            scores.append(np.asarray(reranker.predict([(q.question, texts[i]) for i in cand],
                                                      batch_size=args.batch, show_progress_bar=False)))
            if (qi + 1) % 200 == 0:
                print(f"[rerank] {qi + 1}/{len(queries)} ({time.time() - t:.0f}s)")
        rerank_s = time.time() - t
        per_p = {}
        for p in args.pools:
            vals = {"MRR@3": [], "R@5": [], "EvR": []}
            for qi, q in enumerate(queries):
                cand = hyb[qi][:p]
                order = [cand[j] for j in np.argsort(-scores[qi][:p])] + hyb[qi][p:]
                ranked = [chunks[i] for i in order]
                m = doc_metrics(docs_from_chunks(ranked), q.gold_doc)
                vals["MRR@3"].append(m["MRR@3"])
                vals["R@5"].append(m["R@5"])
                vals["EvR"].append(evidence_recall(budget_context(ranked, args.budget_chars), q))
            per_p[p] = vals
            print(f"  pool={p:<4d} " + "  ".join(f"{n}={np.nanmean(v):.3f}" for n, v in vals.items()))

        md += [f"## {mode}: reranker candidate pool (RRF k = {args.default_k})", "",
               f"Measured reranking time for pool {pool_max}: {1000 * rerank_s / len(queries):.0f} ms per question "
               "(cost grows linearly with the pool).", "",
               "| Pool | MRR@3 | Recall@5 | Evidence recall | Est. ms / question | Δ MRR@3 vs default |",
               "| --- | --- | --- | --- | --- | --- |"]
        base = per_p.get(args.default_pool)
        for p, v in per_p.items():
            cells = [fmt(*boot_ci(v[n])) for n in ("MRR@3", "R@5", "EvR")]
            ms = 1000 * rerank_s / len(queries) * p / pool_max
            test = "-" if base is None or p == args.default_pool else delta_cell(base["MRR@3"], v["MRR@3"])
            md.append(f"| {p}{' (default)' if p == args.default_pool else ''} | " + " | ".join(cells)
                      + f" | {ms:.0f} | {test} |")
            csv_rows.append({"chunking": mode, "sweep": "pool", "value": p,
                             **{n: float(np.nanmean(x)) for n, x in v.items()}, "ms_per_q": ms})
        md.append("")

    (out / "sweep.md").write_text("\n".join(md), encoding="utf-8")
    keys = sorted({k for r in csv_rows for k in r}, key=lambda k: ["chunking", "sweep", "value"].index(k)
                  if k in ("chunking", "sweep", "value") else 9)
    with (out / "sweep.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(csv_rows)
    print("\n" + "\n".join(md))
    print(f"[done] wrote {out / 'sweep.md'}")


if __name__ == "__main__":
    main()
