"""Step 1 - Retrieval experiments.

For each chunking strategy (doc / fixed / structure) runs four retrievers:
  dense      bge-m3 cosine similarity                  (single-stage RAG baseline)
  bm25       BM25Okapi, number-preserving tokenizer
  hybrid     RRF(bm25, dense), k=60
  two_stage  hybrid top-N  ->  bge-reranker-large cross-encoder

Writes  runs/retrieval_<chunking>.jsonl   (per-query metrics + ranked chunk ids)
        runs/retrieval_summary.csv        (mean metrics, one row per config)

Example (PowerShell):
  python retrieve.py --chunking doc fixed structure --n-queries 0
"""
from __future__ import annotations

import argparse
import csv
import re
import time
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from common import (attach_t2_questions, budget_context, build_chunks, doc_metrics,
                    docs_from_chunks, evidence_recall, load_finqa, sample_queries,
                    save_doc_meta, write_jsonl)

STOP = set("the a an of in on for to and or is was were be by with as at from that this "
           "what which how much many did does do its it their are".split())


def bm25_tokenize(s: str) -> list[str]:
    s = s.lower()
    s = re.sub(r"(?<=\d),(?=\d{3})", "", s)          # 5,735 -> 5735 so figures match
    toks = re.findall(r"[a-z]+|\d+(?:\.\d+)?", s)
    return [t for t in toks if t not in STOP]


class DenseIndex:
    def __init__(self, model_name: str, texts: list[str], cache: Path, batch: int, device: str | None):
        self.model_name = model_name
        if model_name == "tfidf":                    # CPU stand-in for quick testing only
            from sklearn.feature_extraction.text import TfidfVectorizer
            self.vec = TfidfVectorizer(sublinear_tf=True, min_df=1)
            self.emb = self.vec.fit_transform(texts)
            return
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name, device=device)
        self.model.max_seq_length = 1024
        if cache.exists():
            self.emb = np.load(cache)
            print(f"[dense] loaded cached embeddings {cache.name}")
        else:
            t = time.time()
            self.emb = self.model.encode(texts, batch_size=batch, normalize_embeddings=True,
                                         show_progress_bar=True, convert_to_numpy=True).astype(np.float32)
            cache.parent.mkdir(parents=True, exist_ok=True)
            np.save(cache, self.emb)
            print(f"[dense] encoded {len(texts)} chunks in {time.time() - t:.0f}s")

    def search_all(self, queries: list[str], top: int) -> list[np.ndarray]:
        if self.model_name == "tfidf":
            sims = (self.vec.transform(queries) @ self.emb.T).toarray()
        else:
            q = self.model.encode(queries, batch_size=64, normalize_embeddings=True,
                                  convert_to_numpy=True).astype(np.float32)
            sims = q @ self.emb.T
        idx = np.argpartition(-sims, kth=min(top, sims.shape[1] - 1), axis=1)[:, :top]
        return [row[np.argsort(-sims[i, row])] for i, row in enumerate(idx)]


def rrf(lists: list[np.ndarray], k: int, top: int) -> list[int]:
    score: dict[int, float] = {}
    for lst in lists:
        for r, i in enumerate(lst, start=1):
            score[int(i)] = score.get(int(i), 0.0) + 1.0 / (k + r)
    return sorted(score, key=score.get, reverse=True)[:top]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="runs")
    ap.add_argument("--chunking", nargs="+", default=["doc", "fixed", "structure"],
                    help="any of: doc fixed structure structure_ctx")
    ap.add_argument("--n-queries", type=int, default=0, help="0 = all 1,147 FinQA test questions")
    ap.add_argument("--query-source", choices=["finqa", "t2"], default="t2",
                    help="t2 = T^2-RAGBench reformulated questions (falls back to finqa if unavailable)")
    ap.add_argument("--dense-model", default="BAAI/bge-m3")
    ap.add_argument("--reranker", default="BAAI/bge-reranker-large", help="'none' to skip, 'lexical' = test stand-in")
    ap.add_argument("--rrf-k", type=int, default=60)
    ap.add_argument("--pool", type=int, default=50, help="hybrid candidates passed to the reranker")
    ap.add_argument("--budget-chars", type=int, default=3000, help="LLM context budget for evidence recall")
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--device", default=None)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    out = Path(args.out_dir)
    docs, queries = load_finqa(Path(args.data_dir))
    if args.query_source == "t2":
        try:
            n = attach_t2_questions(queries, docs)
            print(f"[data] T2-RAGBench questions attached to {n}/{len(queries)} queries")
        except Exception as e:  # noqa: BLE001
            print(f"[data] T2-RAGBench unavailable ({type(e).__name__}: {e}); using FinQA questions")
    save_doc_meta(docs, out / "doc_meta.json")       # company / year for structure_ctx
    queries = sample_queries(queries, args.n_queries, args.seed)
    print(f"[data] corpus = {len(docs)} report pages, queries = {len(queries)}")
    qtexts = [q.question for q in queries]

    reranker = None
    if args.reranker == "lexical":                   # CPU stand-in for quick testing only
        class _Lex:
            def predict(self, pairs, **_):
                return [len(set(bm25_tokenize(a)) & set(bm25_tokenize(b))) for a, b in pairs]
        reranker = _Lex()
    elif args.reranker != "none":
        from sentence_transformers import CrossEncoder
        reranker = CrossEncoder(args.reranker, max_length=512, device=args.device)

    summary = []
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
        print(f"[bm25] done in {time.time() - t:.0f}s")

        tag = args.dense_model.replace("/", "_")
        dense = DenseIndex(args.dense_model, texts, out / "cache" / f"emb_{tag}_{mode}.npy",
                           args.batch, args.device)
        dense_lists = dense.search_all(qtexts, 200)

        rows = []
        t = time.time()
        for qi, q in enumerate(queries):
            ranked = {
                "dense": [int(i) for i in dense_lists[qi]],
                "bm25": [int(i) for i in bm25_lists[qi]],
            }
            ranked["hybrid"] = rrf([bm25_lists[qi], dense_lists[qi]], args.rrf_k, 200)
            if reranker is not None:
                pool = ranked["hybrid"][: args.pool]
                scores = reranker.predict([(q.question, texts[i]) for i in pool],
                                          batch_size=args.batch, show_progress_bar=False)
                order = [pool[j] for j in np.argsort(-np.asarray(scores))]
                ranked["two_stage"] = order + ranked["hybrid"][args.pool:]

            rec = {"qid": q.qid, "question": q.question, "gold_doc": q.gold_doc,
                   "gold_units": q.gold_units, "chunking": mode}
            for name, lst in ranked.items():
                rc = [chunks[i] for i in lst]
                m = doc_metrics(docs_from_chunks(rc), q.gold_doc)
                m["EvR"] = evidence_recall(budget_context(rc, args.budget_chars), q)
                rec[name] = {"metrics": m, "top": [chunks[i].cid for i in lst[:60]]}
            rows.append(rec)
            if reranker is not None and (qi + 1) % 100 == 0:
                print(f"[rerank] {qi + 1}/{len(queries)} ({time.time() - t:.0f}s)")

        write_jsonl(out / f"retrieval_{mode}.jsonl", rows)
        for name in rows[0]:
            if not isinstance(rows[0][name], dict) or "metrics" not in rows[0][name]:
                continue
            keys = rows[0][name]["metrics"].keys()
            mean = {k: float(np.nanmean([r[name]["metrics"][k] for r in rows])) for k in keys}
            summary.append({"chunking": mode, "retriever": name, "n": len(rows), **mean})
            print(f"  {name:10s} " + "  ".join(f"{k}={v:.3f}" for k, v in mean.items()))

    out.mkdir(parents=True, exist_ok=True)
    path = out / "retrieval_summary.csv"
    if path.exists():                                   # keep rows of chunkings not re-run
        with path.open(encoding="utf-8") as f:
            old = [r for r in csv.DictReader(f) if r["chunking"] not in args.chunking]
        summary = old + summary
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    print(f"\n[done] wrote {path}")


if __name__ == "__main__":
    main()
