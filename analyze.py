"""Step 4 - Significance tests, poster tables and poster figures.

Reads runs/retrieval_*.jsonl, runs/generation.jsonl, runs/attribution.jsonl (whatever exists)
Writes results/poster_tables.md  (all numbers with 95% bootstrap CIs + paired tests)
       results/fig_retrieval_mrr.png, fig_retrieval_evidence.png,
       results/fig_generation.png, fig_attribution.png   (300 dpi, poster-ready)

Example (PowerShell):
  python analyze.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from common import read_jsonl  # noqa: E402

# validated categorical palette (light): blue, orange, aqua; text/grid inks
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
TEXT, TEXT2, GRID = "#1f1f1f", "#5f5f5f", "#e7e7e7"
RETRIEVERS = [("dense", "Dense"), ("bm25", "BM25"), ("hybrid", "Hybrid RRF"), ("two_stage", "Two-stage")]
CHUNKINGS = [("doc", "Whole page"), ("fixed", "Fixed 512-char"), ("structure", "Structure-aware"),
             ("fixed_ctx", "Fixed + context"), ("structure_ctx", "Structure + context")]
GEN = [("closed_book", "No retrieval"), ("dense_fixed", "Single-stage RAG\n(dense, fixed)"),
       ("two_stage_fixed", "Two-stage\n(fixed chunks)"), ("two_stage_structure", "Two-stage\n(structure-aware)"),
       ("two_stage_fixed_ctx", "Two-stage\n(fixed + context)"),
       ("two_stage_structure_ctx", "Two-stage\n(structure + context)"),
       ("oracle", "Gold page\n(upper bound)")]
ATTR = [("random", "Random line"), ("lexical", "Number\nstring match"), ("citation", "Model's own\ncitation"),
        ("attention", "Attention\nmass")]


# --------------------------------------------------------------------------- #
def boot_ci(x, n_boot=10000, seed=0):
    x = np.asarray([v for v in x if v == v], dtype=float)
    if len(x) == 0:
        return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, len(x), (n_boot, len(x)))].mean(1)
    return float(x.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def paired_test(a, b, n_boot=10000, seed=0):
    """Paired bootstrap on per-query differences b - a. Returns (delta, lo, hi, p)
    where p is the two-sided bootstrap p-value for 'no difference'."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    keep = (a == a) & (b == b)
    d = b[keep] - a[keep]
    if len(d) == 0:
        return (float("nan"),) * 4
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), (n_boot, len(d)))].mean(1)
    p = 2 * min((means <= 0).mean(), (means >= 0).mean())
    return float(d.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)), float(min(p, 1.0))


def fmt(m, lo, hi, pct=True):
    if m != m:
        return "-"
    return f"{m * 100:.1f} [{lo * 100:.1f}, {hi * 100:.1f}]" if pct else f"{m:.3f} [{lo:.3f}, {hi:.3f}]"


def fmt_test(name, t, pct=True):
    d, lo, hi, p = t
    if d != d:
        return f"| {name} | - | - |"
    s = 100 if pct else 1
    unit = " pts" if pct else ""
    sig = "**yes**" if p < 0.05 else "no"
    return f"| {name} | {d * s:+.1f}{unit} [{lo * s:+.1f}, {hi * s:+.1f}] | p = {p:.3f} ({sig}) |"


# --------------------------------------------------------------------------- #
def style(ax, ylabel):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT2, length=0, labelsize=11)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_ylabel(ylabel, color=TEXT2, fontsize=11)


def bars(ax, x, h, color, err=None, label=None, width=0.8):
    yerr = None
    if err is not None:
        yerr = np.array([[max(0, v - lo) for v, (lo, _) in zip(h, err)],
                         [max(0, hi - v) for v, (_, hi) in zip(h, err)]])
    ax.bar(x, h, width=width, color=color, label=label, edgecolor="white", linewidth=2,
           yerr=yerr, error_kw={"ecolor": TEXT2, "elinewidth": 1, "capsize": 3})
    for xi, v, top in zip(x, h, (yerr[1] if yerr is not None else np.zeros(len(h)))):
        if v == v:
            ax.text(xi, v + top + 0.015, f"{v * 100:.0f}", ha="center", va="bottom", fontsize=10, color=TEXT)


def grouped_retrieval_fig(ret, metric, ylabel, title, path):
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=300)
    modes = [(m, lab) for m, lab in CHUNKINGS if m in ret]
    k = len(modes)
    w = 0.8 / max(k, 1)
    names = [r for r, _ in RETRIEVERS if any(r in ret[m][0] for m, _ in modes)]
    for j, (m, lab) in enumerate(modes):
        hs, errs = [], []
        for r in names:
            v = [x[r]["metrics"][metric] for x in ret[m]] if r in ret[m][0] else []
            mean, lo, hi = boot_ci(v)
            hs.append(mean)
            errs.append((lo, hi))
        x = np.arange(len(names)) + (j - (k - 1) / 2) * w
        bars(ax, x, hs, SERIES[j], errs, lab, width=w)
    ax.set_xticks(np.arange(len(names)), [dict(RETRIEVERS)[r] for r in names])
    ax.set_ylim(0, 1.08)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    style(ax, ylabel)
    ax.set_title(title, loc="left", fontsize=13, color=TEXT, pad=26)
    ax.legend(frameon=False, ncol=k, loc="upper left", bbox_to_anchor=(0, 1.1), fontsize=10,
              labelcolor=TEXT, handlelength=1, handleheight=1)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def single_fig(labels, stats, ylabel, title, path):
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=300)
    x = np.arange(len(labels))
    bars(ax, x, [s[0] for s in stats], SERIES[0], [(s[1], s[2]) for s in stats], width=0.6)
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 1.08)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    style(ax, ylabel)
    ax.set_title(title, loc="left", fontsize=13, color=TEXT, pad=12)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default="runs")
    ap.add_argument("--out-dir", default="results")
    args = ap.parse_args()
    run, out = Path(args.run_dir), Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    md = ["# Poster tables", "", "All values: mean [95% bootstrap CI], in %. "
          "Paired bootstrap tests use 10,000 resamples over the same queries.", ""]

    # ---------------- retrieval ----------------
    ret = {m: read_jsonl(run / f"retrieval_{m}.jsonl") for m, _ in CHUNKINGS
           if (run / f"retrieval_{m}.jsonl").exists()}
    if ret:
        n = len(next(iter(ret.values())))
        md += [f"## 1. Retrieval (FinQA test, n = {n} questions, corpus = 2,789 report pages)", "",
               "| Chunking | Retriever | Recall@1 | Recall@5 | MRR@3 | nDCG@5 | Evidence recall (3k-char context) |",
               "| --- | --- | --- | --- | --- | --- | --- |"]
        for m, mlab in CHUNKINGS:
            if m not in ret:
                continue
            for r, rlab in RETRIEVERS:
                if r not in ret[m][0]:
                    continue
                cells = [fmt(*boot_ci([x[r]["metrics"][k] for x in ret[m]]))
                         for k in ("R@1", "R@5", "MRR@3", "nDCG@5", "EvR")]
                md.append(f"| {mlab} | {rlab} | " + " | ".join(cells) + " |")

        md += ["", "**Paired tests (retrieval)**", "", "| Comparison | Δ [95% CI] | p |", "| --- | --- | --- |"]

        def col(m, r, k):
            if m not in ret or r not in ret[m][0]:
                return None
            d = {x["qid"]: x[r]["metrics"][k] for x in ret[m]}
            return d

        def test(name, a, b):
            if a is None or b is None:
                return
            ids = sorted(set(a) & set(b))
            md.append(fmt_test(name, paired_test([a[i] for i in ids], [b[i] for i in ids])))

        for k in ("MRR@3", "EvR"):
            test(f"{k}: BM25 vs Dense (fixed)", col("fixed", "dense", k), col("fixed", "bm25", k))
            test(f"{k}: Hybrid vs BM25 (fixed)", col("fixed", "bm25", k), col("fixed", "hybrid", k))
            test(f"{k}: Two-stage vs Hybrid (fixed)", col("fixed", "hybrid", k), col("fixed", "two_stage", k))
            test(f"{k}: Structure vs Fixed (two-stage)", col("fixed", "two_stage", k), col("structure", "two_stage", k))
            test(f"{k}: Full pipeline vs Single-stage dense (fixed)", col("fixed", "dense", k),
                 col("structure", "two_stage", k))
            test(f"{k}: Structure+context vs Structure (two-stage)", col("structure", "two_stage", k),
                 col("structure_ctx", "two_stage", k))
            test(f"{k}: Fixed+context vs Fixed (two-stage) [metadata effect]", col("fixed", "two_stage", k),
                 col("fixed_ctx", "two_stage", k))
            test(f"{k}: Structure+context vs Fixed+context (two-stage) [structure effect]",
                 col("fixed_ctx", "two_stage", k), col("structure_ctx", "two_stage", k))
            test(f"{k}: Structure+context vs Fixed (two-stage)", col("fixed", "two_stage", k),
                 col("structure_ctx", "two_stage", k))
        md.append("")

        grouped_retrieval_fig(ret, "MRR@3", "MRR@3",
                              "Document ranking quality (MRR@3) by retriever and chunking",
                              out / "fig_retrieval_mrr.png")
        grouped_retrieval_fig(ret, "EvR", "Gold rows/sentences in LLM context",
                              "Evidence recall within a 3,000-character context",
                              out / "fig_retrieval_evidence.png")

    # ---------------- generation ----------------
    if (run / "generation.jsonl").exists():
        gen = read_jsonl(run / "generation.jsonl")
        by = {s: {r["qid"]: r for r in gen if r["setting"] == s} for s, _ in GEN}
        by = {s: v for s, v in by.items() if v}
        n = len(next(iter(by.values())))
        md += [f"## 2. Generation (Qwen2.5-7B-Instruct, n = {n} questions)", "",
               "| Setting | Number Match | Number grounding (faithfulness proxy) | Citation precision | Citation recall |",
               "| --- | --- | --- | --- | --- |"]
        stats, labels = [], []
        for s, lab in GEN:
            if s not in by:
                continue
            rs = list(by[s].values())
            nm = boot_ci([r["number_match"] for r in rs])
            stats.append(nm)
            labels.append(lab)
            cells = [fmt(*nm)] + [fmt(*boot_ci([r[k] for r in rs])) for k in
                                  ("grounding", "cite_precision", "cite_recall")]
            md.append(f"| {lab.replace(chr(10), ' ')} | " + " | ".join(cells) + " |")
        md += ["", "**Paired tests (Number Match)**", "", "| Comparison | Δ [95% CI] | p |", "| --- | --- | --- |"]
        for a, b in [("dense_fixed", "two_stage_fixed"), ("two_stage_fixed", "two_stage_structure"),
                     ("dense_fixed", "two_stage_structure"), ("closed_book", "dense_fixed"),
                     ("two_stage_structure", "oracle"), ("two_stage_structure", "two_stage_structure_ctx"),
                     ("two_stage_fixed", "two_stage_structure_ctx"), ("dense_fixed", "two_stage_structure_ctx"),
                     ("two_stage_fixed", "two_stage_fixed_ctx"), ("two_stage_fixed_ctx", "two_stage_structure_ctx")]:
            if a in by and b in by:
                ids = sorted(set(by[a]) & set(by[b]))
                t = paired_test([by[a][i]["number_match"] for i in ids], [by[b][i]["number_match"] for i in ids])
                md.append(fmt_test(f"{dict(GEN)[b]} vs {dict(GEN)[a]}".replace("\n", " "), t))
        md.append("")
        single_fig(labels, stats, "Number Match", "Answer accuracy (Number Match) by retrieval setting",
                   out / "fig_generation.png")

    # ---------------- attribution ----------------
    if (run / "attribution.jsonl").exists():
        att = read_jsonl(run / "attribution.jsonl")
        for setting in ("two_stage_structure", "two_stage_structure_ctx", "oracle"):
            rs = [r for r in att if r["setting"] == setting]
            if not rs:
                continue
            methods = [(m, lab) for m, lab in ATTR if f"{m}_hit1" in rs[0]]
            md += [f"## 3. Attribution - {setting} (n = {len(rs)} answers with a gold line in context; "
                   f"mean {np.mean([r['n_lines'] for r in rs]):.1f} candidate lines)", "",
                   "| Method | Hit@1 | Hit@3 (citation: any cited line correct) |", "| --- | --- | --- |"]
            stats = []
            for m, lab in methods:
                h1 = boot_ci([r[f"{m}_hit1"] for r in rs])
                h3 = boot_ci([r[f"{m}_hit3"] if f"{m}_hit3" in r else r["citation_hit_any"] for r in rs])
                stats.append(h1)
                md.append(f"| {lab.replace(chr(10), ' ')} | {fmt(*h1)} | {fmt(*h3)} |")
            md += ["", "| Comparison (Hit@1) | Δ [95% CI] | p |", "| --- | --- | --- |"]
            names = [m for m, _ in methods]
            for a, b in [("random", "attention"), ("lexical", "attention"), ("citation", "attention"),
                         ("random", "citation")]:
                if a in names and b in names:
                    md.append(fmt_test(f"{b} vs {a}", paired_test([r[f'{a}_hit1'] for r in rs],
                                                                  [r[f'{b}_hit1'] for r in rs])))
            # attribution accuracy split by answer correctness (is attention more reliable on correct answers?)
            if "attention" in names:
                for ok, lab in ((1.0, "correct answers"), (0.0, "wrong answers")):
                    sub = [r["attention_hit1"] for r in rs if r["number_match"] == ok]
                    if sub:
                        md.append(f"\nAttention Hit@1 on {lab}: {fmt(*boot_ci(sub))} (n = {len(sub)})")
            md.append("")
            if setting == "two_stage_structure":
                single_fig([lab for _, lab in methods], stats, "Hit@1 (top line is a gold line)",
                           "Which method finds the table row / sentence behind the answer?",
                           out / "fig_attribution.png")

    (out / "poster_tables.md").write_text("\n".join(md), encoding="utf-8")
    print(f"[done] wrote {out / 'poster_tables.md'} and figures in {out}/")


if __name__ == "__main__":
    main()
