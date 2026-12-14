"""Shared utilities: data loading, chunking, metrics, number parsing.

Data source: original FinQA (github.com/czyssrs/FinQA). Corpus = every unique
report page in train+dev+test (~2.8k pages, same documents as the T^2-RAGBench
FinQA subset). Queries = FinQA test questions, which carry gold_inds
(the exact table rows / text sentences the answer depends on).

Optional: --query-source t2 replaces each question with its reformulated,
context-independent version from T^2-RAGBench (needs `datasets` + Hugging Face).
"""
from __future__ import annotations

import json
import math
import random
import re
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

FINQA_URL = "https://raw.githubusercontent.com/czyssrs/FinQA/main/dataset/{split}.json"


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@dataclass
class Doc:
    doc_id: str                      # e.g. "ETR/2016/page_23.pdf"
    text: list[str]                  # pre_text + post_text sentences (FinQA "text_i" index)
    n_pre: int                       # number of pre_text sentences (table sits after these)
    table: list[list[str]]           # table[0] is the header row (FinQA "table_i" index)
    company: str = ""                # company name (T^2-RAGBench) or ticker from the file name
    year: str = ""                   # report year

    @property
    def label(self) -> str:
        return f"{self.company} {self.year} annual report".strip()

    def unit_text(self, unit: str) -> str:
        kind, idx = unit.split("_")
        idx = int(idx)
        if kind == "text":
            return self.text[idx]
        return render_row(self.table, idx)

    def all_units(self) -> list[str]:
        pre = [f"text_{i}" for i in range(self.n_pre)]
        rows = [f"table_{i}" for i in range(len(self.table))]
        post = [f"text_{i}" for i in range(self.n_pre, len(self.text))]
        return pre + rows + post


@dataclass
class Query:
    qid: str
    question: str                    # text actually used for retrieval / generation
    original_question: str
    gold_doc: str
    gold_units: list[str]            # e.g. ["table_1", "table_8"]
    answer: float | str              # exe_ans (float, or "yes"/"no")
    answer_str: str                  # human-rounded answer string, e.g. "14%"
    program: str
    meta: dict = field(default_factory=dict)


def _download(split: str, data_dir: Path) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / f"{split}.json"
    if not path.exists():
        print(f"[data] downloading FinQA {split} ...")
        urllib.request.urlretrieve(FINQA_URL.format(split=split), path)
    return path


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def load_finqa(data_dir: Path) -> tuple[dict[str, Doc], list[Query]]:
    docs: dict[str, Doc] = {}
    queries: list[Query] = []
    for split in ("train", "dev", "test"):
        records = json.loads(_download(split, data_dir).read_text(encoding="utf-8"))
        for r in records:
            fn = r["filename"]
            if fn not in docs:
                pre = [_clean(s) for s in r["pre_text"]]
                post = [_clean(s) for s in r["post_text"]]
                table = [[_clean(c) for c in row] for row in r["table"]]
                parts = fn.split("/")
                docs[fn] = Doc(fn, pre + post, len(pre), table,
                               company=parts[0] if parts else "", year=parts[1] if len(parts) > 1 else "")
            if split == "test":
                qa = r["qa"]
                queries.append(Query(
                    qid=r["id"], question=qa["question"], original_question=qa["question"],
                    gold_doc=fn, gold_units=sorted(qa["gold_inds"].keys()),
                    answer=qa["exe_ans"], answer_str=str(qa.get("answer", "")),
                    program=qa.get("program", ""),
                ))
    return docs, queries


def attach_t2_questions(queries: list[Query], docs: dict[str, "Doc"] | None = None) -> int:
    """Swap in T^2-RAGBench's reformulated questions. Returns #queries matched.
    With docs given, also sets each page's company name and report year."""
    from datasets import load_dataset  # optional dependency

    ds = load_dataset("G4KMU/t2-ragbench", "FinQA")
    by_file: dict[str, list[dict]] = {}
    splits = ds.values() if hasattr(ds, "values") else [ds]
    for split in splits:
        for row in split:
            fn = str(row.get("file_name", "")).removeprefix("pdf/")
            by_file.setdefault(fn, []).append(row)
            if docs is not None and fn in docs and row.get("company_name"):
                docs[fn].company = str(row["company_name"]).strip()
                if row.get("report_year"):
                    docs[fn].year = str(row["report_year"]).strip()

    def num(x):
        try:
            return float(str(x).replace("%", "").replace(",", ""))
        except ValueError:
            return None

    matched = 0
    for q in queries:
        cands = by_file.get(q.gold_doc, [])
        if not cands:
            continue
        exact_id = [c for c in cands if str(c.get("id")) == q.qid]
        same_ans = [c for c in cands if str(c.get("original_answer", "")).strip() == q.answer_str.strip()]
        pool = exact_id or same_ans or cands
        if len(pool) > 1 and isinstance(q.answer, float):
            pool.sort(key=lambda c: abs((num(c.get("program_answer")) or 1e18) - q.answer))
        best = pool[0]
        if exact_id or same_ans or len(cands) == 1:
            q.question = best["question"]
            q.meta["company"] = best.get("company_name")
            q.meta["year"] = best.get("report_year")
            matched += 1
    return matched


def save_doc_meta(docs: dict[str, "Doc"], path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {k: {"company": d.company, "year": d.year} for k, d in docs.items()}
    path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")


def load_doc_meta(docs: dict[str, "Doc"], path: Path) -> bool:
    """Restore company / year saved by retrieve.py (falls back to ticker / folder year)."""
    if not path.exists():
        return False
    for k, m in json.loads(path.read_text(encoding="utf-8")).items():
        if k in docs:
            docs[k].company, docs[k].year = m.get("company", docs[k].company), m.get("year", docs[k].year)
    return True


def sample_queries(queries: list[Query], n: int | None, seed: int = 0) -> list[Query]:
    if not n or n >= len(queries):
        return list(queries)
    rng = random.Random(seed)
    return sorted(rng.sample(queries, n), key=lambda q: q.qid)


# --------------------------------------------------------------------------- #
# Chunking
# --------------------------------------------------------------------------- #
@dataclass
class Chunk:
    cid: str
    doc_id: str
    text: str                        # text that is indexed / shown to the reranker
    units: list[str]                 # FinQA unit ids covered by this chunk
    show_len: int = 0                # chars the LLM actually sees (0 = len(text))
    unit_show: dict | None = None    # per-unit visible length; budget counts each unit once


def render_row(table: list[list[str]], i: int) -> str:
    """Structure-aware row serialization: every cell carries its column header."""
    header = table[0] if table else []
    row = table[i]
    if i == 0:
        return "columns: " + " | ".join(c for c in row if c)
    label = row[0] if row else ""
    cells = []
    for j, cell in enumerate(row[1:], start=1):
        col = header[j] if j < len(header) and header[j] else f"col{j}"
        cells.append(f"{col}: {cell}")
    return f"{label} | " + " | ".join(cells)


def naive_serialize(doc: Doc) -> tuple[str, list[tuple[int, int, str]]]:
    """Flatten a page the way a PDF-to-text tool would; return text + unit char spans."""
    parts, spans, pos = [], [], 0

    def add(s: str, unit: str):
        nonlocal pos
        parts.append(s)
        spans.append((pos, pos + len(s), unit))
        pos += len(s) + 1

    for i in range(doc.n_pre):
        add(doc.text[i], f"text_{i}")
    for i, row in enumerate(doc.table):
        add(" ".join(row), f"table_{i}")          # cells lose their headers
    for i in range(doc.n_pre, len(doc.text)):
        add(doc.text[i], f"text_{i}")
    return " ".join(parts), spans


def chunk_doc_level(doc: Doc) -> list[Chunk]:
    text, _ = naive_serialize(doc)
    return [Chunk(f"{doc.doc_id}#doc", doc.doc_id, text, doc.all_units())]


def chunk_fixed(doc: Doc, size: int = 512, overlap: int = 64) -> list[Chunk]:
    text, spans = naive_serialize(doc)
    out, start, k = [], 0, 0
    while start < len(text):
        end = min(len(text), start + size)
        units = [u for (a, b, u) in spans if a < end and b > start]
        out.append(Chunk(f"{doc.doc_id}#fx{k}", doc.doc_id, text[start:end], units))
        if end == len(text):
            break
        start, k = end - overlap, k + 1
    return out


def chunk_structure(doc: Doc, text_window: int = 3) -> list[Chunk]:
    """Table rows become their own chunks (header-aware, with the table's lead-in
    sentence as a caption); text is grouped into windows of consecutive sentences."""
    out: list[Chunk] = []
    caption = doc.text[doc.n_pre - 1][:200] if doc.n_pre > 0 else ""

    def text_windows(lo: int, hi: int, tag: str):
        for k, s in enumerate(range(lo, hi, text_window)):
            ids = list(range(s, min(hi, s + text_window)))
            out.append(Chunk(f"{doc.doc_id}#{tag}{k}", doc.doc_id,
                             " ".join(doc.text[i] for i in ids), [f"text_{i}" for i in ids],
                             show_len=sum(len(doc.text[i]) + 20 for i in ids)))

    text_windows(0, doc.n_pre, "pre")
    for i in range(1, len(doc.table)):
        body = render_row(doc.table, i)
        txt = f"table: {caption} || {body}" if caption else body
        out.append(Chunk(f"{doc.doc_id}#row{i}", doc.doc_id, txt, [f"table_{i}"],
                         show_len=len(body) + 20))   # caption is for retrieval only, not shown to the LLM
    if len(doc.table) == 1:  # header-only table: keep it so nothing is lost
        out.append(Chunk(f"{doc.doc_id}#row0", doc.doc_id, render_row(doc.table, 0), ["table_0"]))
    text_windows(doc.n_pre, len(doc.text), "post")
    return out


def chunk_structure_ctx(doc: Doc, text_window: int = 3) -> list[Chunk]:
    """Structure-aware chunks WITH context (Experiment B):
    - every chunk's retrieval text starts with the company and report year;
    - a table-row chunk shows the LLM the header row and the rows directly above and
      below it, so multi-row calculations keep their neighbours.
    Retrieval still keys on the focal row; the neighbours are only added to what is shown."""
    out: list[Chunk] = []
    head = doc.label
    caption = doc.text[doc.n_pre - 1][:200] if doc.n_pre > 0 else ""

    def shown(units):
        return {u: len(doc.unit_text(u)) + 20 for u in units}

    def text_windows(lo: int, hi: int, tag: str):
        for k, s in enumerate(range(lo, hi, text_window)):
            ids = list(range(s, min(hi, s + text_window)))
            units = [f"text_{i}" for i in ids]
            out.append(Chunk(f"{doc.doc_id}#c{tag}{k}", doc.doc_id,
                             f"{head} | " + " ".join(doc.text[i] for i in ids), units,
                             unit_show=shown(units)))

    text_windows(0, doc.n_pre, "pre")
    n = len(doc.table)
    for i in range(1, n):
        units = (["table_0"] + [f"table_{j}" for j in (i - 1, i, i + 1) if 1 <= j < n])
        body = render_row(doc.table, i)
        txt = f"{head} | table: {caption} || {body}" if caption else f"{head} | {body}"
        out.append(Chunk(f"{doc.doc_id}#crow{i}", doc.doc_id, txt, units, unit_show=shown(units)))
    if n == 1:
        out.append(Chunk(f"{doc.doc_id}#crow0", doc.doc_id, f"{head} | " + render_row(doc.table, 0),
                         ["table_0"], unit_show=shown(["table_0"])))
    text_windows(doc.n_pre, len(doc.text), "post")
    return out


def chunk_fixed_ctx(doc: Doc) -> list[Chunk]:
    """Control for Experiment B: the same fixed 512-char chunks, each prefixed with the
    company and report year (no table structure, no neighbouring rows)."""
    out = []
    for c in chunk_fixed(doc):
        out.append(Chunk(c.cid.replace("#fx", "#cfx"), c.doc_id, f"{doc.label} | {c.text}", c.units))
    return out


CHUNKERS = {"doc": chunk_doc_level, "fixed": chunk_fixed, "structure": chunk_structure,
            "fixed_ctx": chunk_fixed_ctx, "structure_ctx": chunk_structure_ctx}


def build_chunks(docs: dict[str, Doc], mode: str) -> list[Chunk]:
    fn = CHUNKERS[mode]
    return [c for d in docs.values() for c in fn(d)]


# --------------------------------------------------------------------------- #
# Retrieval metrics
# --------------------------------------------------------------------------- #
def docs_from_chunks(ranked_chunks: list[Chunk]) -> list[str]:
    """Doc ranking = order of each doc's best chunk (max-pooling)."""
    seen, out = set(), []
    for c in ranked_chunks:
        if c.doc_id not in seen:
            seen.add(c.doc_id)
            out.append(c.doc_id)
    return out


def doc_metrics(ranked_docs: list[str], gold: str) -> dict[str, float]:
    rank = ranked_docs.index(gold) + 1 if gold in ranked_docs else math.inf
    return {
        "R@1": float(rank <= 1),
        "R@5": float(rank <= 5),
        "R@10": float(rank <= 10),
        "MRR@3": 1.0 / rank if rank <= 3 else 0.0,
        "nDCG@5": 1.0 / math.log2(rank + 1) if rank <= 5 else 0.0,
    }


def budget_context(ranked_chunks: list[Chunk], budget_chars: int) -> list[Chunk]:
    """Greedily take chunks in rank order until the character budget is used.
    Length = what the LLM is shown (structure chunks: the labelled lines, without the
    retrieval-only table caption), so every setting gets the same visible budget."""
    out, used, seen = [], 0, set()
    for c in ranked_chunks:
        if c.unit_show:                       # overlapping chunks: count each shown line once
            new = {u: v for u, v in c.unit_show.items() if (c.doc_id, u) not in seen}
            if not new:
                continue
            n = sum(new.values())
        else:
            n = c.show_len or len(c.text)
        if used and used + n > budget_chars:
            continue
        out.append(c)
        used += n
        if c.unit_show:
            seen.update((c.doc_id, u) for u in c.unit_show)
        if used >= budget_chars:
            break
    return out


def evidence_recall(context: list[Chunk], q: Query) -> float:
    """Share of the gold rows/sentences that made it into the LLM's context."""
    if not q.gold_units:
        return float("nan")
    have = {(c.doc_id, u) for c in context for u in c.units}
    return sum((q.gold_doc, u) in have for u in q.gold_units) / len(q.gold_units)


# --------------------------------------------------------------------------- #
# Numbers
# --------------------------------------------------------------------------- #
NUM_RE = re.compile(r"-?\(?\$?\s?\d[\d,]*\.?\d*\)?%?")


def parse_number(s: str) -> float | None:
    if s is None:
        return None
    s = str(s).strip().lower().replace("\u2212", "-")
    m = re.search(r"-?\$?\s?\(?\d[\d,]*\.?\d*", s)
    if not m:
        return None
    tok = m.group(0)
    neg = tok.startswith("-") or tok.startswith("(") or "(" in tok
    try:
        v = float(re.sub(r"[^\d.]", "", tok))
    except ValueError:
        return None
    return -v if neg else v


def numbers_in(s: str) -> list[float]:
    vals = []
    for m in re.finditer(r"\d[\d,]*\.?\d*", s):
        try:
            vals.append(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return vals


def number_match(pred: str, gold: float | str, rel_tol: float = 0.01) -> bool:
    """FinQA-style numeric match. Accepts percent/fraction scaling (14% vs 0.1446)
    and answers that are a correct rounding of the gold value."""
    if isinstance(gold, str):
        return gold.strip().lower() in str(pred).strip().lower()[:12]
    p = parse_number(pred)
    if p is None:
        return False
    for g in (gold, gold * 100, gold / 100):
        if g == 0:
            if abs(p) < 1e-6:
                return True
            continue
        if abs(p - g) / abs(g) <= rel_tol:
            return True
        dec = len(str(p).split(".")[1]) if "." in str(p) and not str(p).endswith(".0") else 0
        if abs(p - g) <= 0.5 * 10 ** (-dec) + 1e-9 and abs(g) >= 1:
            return True
    return False


def answer_match(pred: str, gold: float | str, gold_str: str = "") -> bool:
    """Match against FinQA's executed answer, or its human-written answer string
    (the two disagree on a few percent of FinQA items, e.g. units or sign)."""
    if number_match(pred, gold):
        return True
    g2 = parse_number(gold_str) if gold_str else None
    if g2 is not None and "%" in gold_str:
        g2 = g2 / 100
    return g2 is not None and number_match(pred, g2)


def write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
