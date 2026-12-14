"""Field-weighted Okapi BM25+ lexical search index with spell correction."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from app.models import Product

STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "in",
    "into", "is", "it", "of", "on", "or", "that", "the", "to", "with", "using",
})

TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)?")


def normalize_token(tok: str) -> str:
    """Lightweight suffix stripping for consistent English lexical matching."""
    tok = tok.lower().strip("-")
    if len(tok) <= 3:
        return tok
    if tok.endswith("ies") and len(tok) > 4:
        return tok[:-3] + "y"
    if tok.endswith("ing") and len(tok) > 5:
        return tok[:-3]
    if tok.endswith("ed") and len(tok) > 4:
        return tok[:-2]
    if tok.endswith("s") and not tok.endswith("ss") and len(tok) > 3:
        return tok[:-1]
    return tok


def tokenize(text: str) -> list[str]:
    raw = TOKEN_RE.findall(text.lower())
    out: list[str] = []
    for t in raw:
        if t in STOPWORDS:
            continue
        # Keep both hyphenated compound and sub-parts for e.g. usb-c / noise-cancelling
        if "-" in t:
            parts = [normalize_token(p) for p in t.split("-") if p and p not in STOPWORDS]
            out.extend(parts)
            out.append(t.replace("-", ""))
        else:
            out.append(normalize_token(t))
    return [t for t in out if t]


class BM25Index:
    """Multi-field Okapi BM25+ index over Product documents."""

    def __init__(self, products: list[Product], k1: float = 1.4, b: float = 0.65, delta: float = 0.5):
        self.k1 = k1
        self.b = b
        self.delta = delta
        self.products = products
        self.num_docs = len(products)
        self.item_ids = [p.item_id for p in products]

        # Field weights reflect e-commerce lexical relevance importance
        self.field_weights = {
            "title": 3.0,
            "brand_cat": 2.2,
            "tags": 2.0,
            "description": 1.0,
        }

        self.doc_tf: list[Counter[str]] = []
        self.doc_len: list[float] = []
        self.df: dict[str, int] = defaultdict(int)
        self.raw_vocab: set[str] = set()

        for p in products:
            tf: Counter[str] = Counter()
            fields = {
                "title": p.title,
                "brand_cat": f"{p.brand} {p.category} {p.subcategory} {p.colorway} {p.material}",
                "tags": " ".join(p.tags),
                "description": p.description,
            }
            for raw_word in TOKEN_RE.findall(f"{p.title} {p.brand} {p.subcategory} {' '.join(p.tags)}".lower()):
                if len(raw_word) >= 3 and raw_word not in STOPWORDS:
                    self.raw_vocab.add(raw_word)

            for field_name, text in fields.items():
                w = self.field_weights[field_name]
                for tok in tokenize(text):
                    tf[tok] += w

            self.doc_tf.append(tf)
            dl = sum(tf.values())
            self.doc_len.append(dl)
            for term in tf:
                self.df[term] += 1

        self.avgdl = sum(self.doc_len) / max(1, self.num_docs)
        self.idf: dict[str, float] = {
            term: math.log(1.0 + (self.num_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in self.df.items()
        }

    def suggest_correction(self, query: str) -> str | None:
        """Return a typo-corrected query string if an unknown token closely matches catalog vocab."""
        raw_tokens = TOKEN_RE.findall(query.lower())
        if not raw_tokens:
            return None
        changed = False
        corrected: list[str] = []
        for tok in raw_tokens:
            norm = normalize_token(tok)
            if tok in STOPWORDS or norm in self.df or tok in self.raw_vocab or len(tok) < 4:
                corrected.append(tok)
                continue
            best_word = tok
            best_ratio = 0.0
            for cand in self.raw_vocab:
                if abs(len(cand) - len(tok)) > 2:
                    continue
                r = SequenceMatcher(None, tok, cand).ratio()
                if r > best_ratio:
                    best_ratio = r
                    best_word = cand
            if best_ratio >= 0.78:
                corrected.append(best_word)
                changed = True
            else:
                corrected.append(tok)
        return " ".join(corrected) if changed else None

    def score_all(self, query: str) -> tuple[list[float], list[list[str]]]:
        """Return raw BM25+ scores and matched query terms for every document."""
        q_tokens = tokenize(query)
        if not q_tokens:
            return [0.0] * self.num_docs, [[] for _ in range(self.num_docs)]

        scores = [0.0] * self.num_docs
        matched_terms: list[list[str]] = [[] for _ in range(self.num_docs)]
        unique_q = list(dict.fromkeys(q_tokens))

        for doc_idx in range(self.num_docs):
            tf = self.doc_tf[doc_idx]
            dl = self.doc_len[doc_idx]
            norm_len = 1.0 - self.b + self.b * (dl / max(1e-6, self.avgdl))
            s = 0.0
            hits: list[str] = []
            for term in unique_q:
                freq = tf.get(term, 0.0)
                if freq <= 0.0:
                    continue
                idf = self.idf.get(term, 0.0)
                tf_component = ((freq * (self.k1 + 1.0)) / (freq + self.k1 * norm_len)) + self.delta
                s += idf * tf_component
                hits.append(term)
            scores[doc_idx] = s
            matched_terms[doc_idx] = hits

        return scores, matched_terms
