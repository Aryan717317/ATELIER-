"""Hybrid Search & Personalization Reranker combining BM25+, Dense Vector Search, RRF, and Facets."""

from __future__ import annotations

import time
from collections import Counter
import numpy as np

from app.engine.bm25 import BM25Index
from app.engine.recommender import HybridRecommender
from app.engine.semantic import SemanticEngine
from app.models import (
    FacetBucket,
    Product,
    RankedProduct,
    ScoreBreakdown,
    SearchFacets,
    SearchMode,
    SearchResponse,
    SortBy,
    SuggestResponse,
)


def _min_max_norm(arr: np.ndarray) -> np.ndarray:
    mx = float(np.max(arr))
    mn = float(np.min(arr))
    if mx - mn < 1e-8:
        return np.zeros_like(arr, dtype=np.float32)
    return ((arr - mn) / (mx - mn)).astype(np.float32)


def _price_bucket_label(price: float) -> str:
    if price < 75:
        return "Under $75"
    if price < 150:
        return "$75 – $150"
    if price < 300:
        return "$150 – $300"
    return "$300+"


class HybridSearchRanker:
    """
    Two-stage Search & Ranking Pipeline:
      Stage 1: Parallel BM25+ Lexical Retrieval & Dense Semantic Vector Retrieval
      Stage 2: Reciprocal Rank Fusion (RRF) + Weighted Feature Reranking
               (Lexical + Semantic + User Personalization + Popularity Prior)
      Stage 3: Faceted Filtering, Dynamic Facet Aggregation & Explainable Breakdowns
    """

    def __init__(
        self,
        products: list[Product],
        bm25: BM25Index,
        semantic: SemanticEngine,
        recommender: HybridRecommender,
    ):
        self.products = products
        self.bm25 = bm25
        self.semantic = semantic
        self.recommender = recommender
        self.n_items = len(products)
        self.categories = sorted({p.category for p in products})

    def suggest(self, query: str, limit: int = 6) -> SuggestResponse:
        q = query.strip().lower()
        if not q:
            trending = sorted(self.products, key=lambda p: p.sales_count, reverse=True)[:limit]
            return SuggestResponse(
                query=query,
                completions=[
                    "noise cancelling headphones",
                    "mechanical keyboard",
                    "warm ambient desk lamp",
                    "pour over coffee kettle",
                    "titanium field watch",
                    "waterproof commuter backpack",
                ],
                matching_categories=self.categories[:4],
                top_items=trending,
            )

        # Prefix & substring completions over subcategories, tags, and brands
        candidates: list[str] = []
        for p in self.products:
            candidates.append(p.subcategory.lower())
            candidates.append(f"{p.brand.lower()} {p.subcategory.lower()}")
            for t in p.tags:
                if len(t) > 2:
                    candidates.append(t)

        scored_phrases: Counter[str] = Counter()
        for phrase in candidates:
            if phrase.startswith(q):
                scored_phrases[phrase] += 5
            elif q in phrase:
                scored_phrases[phrase] += 2

        completions = [p for p, _ in scored_phrases.most_common(limit)]
        matching_cats = [c for c in self.categories if q in c.lower()]

        # Quick top items by semantic + lexical title prefix
        sem_scores = self.semantic.score_all(q)
        for i, p in enumerate(self.products):
            if q in p.title.lower():
                sem_scores[i] += 0.35
        top_idx = np.argsort(-sem_scores)[:limit]
        top_items = [self.products[int(i)] for i in top_idx]

        return SuggestResponse(
            query=query,
            completions=completions,
            matching_categories=matching_cats,
            top_items=top_items,
        )

    def search(
        self,
        query: str = "",
        user_id: str | None = None,
        mode: SearchMode = "hybrid",
        alpha_bm25: float = 0.45,
        alpha_semantic: float = 0.55,
        personalization_weight: float = 0.18,
        popularity_weight: float = 0.08,
        category: str | None = None,
        brand: str | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        min_rating: float | None = None,
        in_stock_only: bool = False,
        sort_by: SortBy = "relevance",
        limit: int = 24,
        rrf_k: int = 35,
    ) -> SearchResponse:
        t0 = time.perf_counter()
        raw_query = query.strip()
        effective_query = raw_query
        corrected_from: str | None = None

        # Stage 1A: Lexical BM25
        t_bm25_0 = time.perf_counter()
        if raw_query:
            bm25_raw_list, matched_terms_list = self.bm25.score_all(raw_query)
            bm25_raw = np.array(bm25_raw_list, dtype=np.float32)
            # Typo tolerance: if BM25 yields weak hits, check edit-distance spell correction
            if float(np.max(bm25_raw)) < 1.8:
                corr = self.bm25.suggest_correction(raw_query)
                if corr and corr != raw_query.lower():
                    corrected_from = raw_query
                    effective_query = corr
                    bm25_raw_list, matched_terms_list = self.bm25.score_all(effective_query)
                    bm25_raw = np.array(bm25_raw_list, dtype=np.float32)
        else:
            bm25_raw = np.zeros(self.n_items, dtype=np.float32)
            matched_terms_list = [[] for _ in range(self.n_items)]
        t_bm25_ms = (time.perf_counter() - t_bm25_0) * 1000.0

        # Stage 1B: Dense Semantic Vector Retrieval
        t_sem_0 = time.perf_counter()
        sem_raw = self.semantic.score_all(effective_query) if effective_query else np.zeros(self.n_items, dtype=np.float32)
        t_sem_ms = (time.perf_counter() - t_sem_0) * 1000.0

        # Stage 2: Fusion & Personalization Reranking
        t_rerank_0 = time.perf_counter()
        bm25_norm = _min_max_norm(bm25_raw)
        sem_norm = _min_max_norm(sem_raw)

        # Reciprocal Rank Fusion (RRF)
        bm25_order = np.argsort(-bm25_raw)
        sem_order = np.argsort(-sem_raw)
        bm25_ranks = np.empty(self.n_items, dtype=np.float32)
        sem_ranks = np.empty(self.n_items, dtype=np.float32)
        bm25_ranks[bm25_order] = np.arange(1, self.n_items + 1, dtype=np.float32)
        sem_ranks[sem_order] = np.arange(1, self.n_items + 1, dtype=np.float32)

        rrf_raw = np.zeros(self.n_items, dtype=np.float32)
        if effective_query:
            # Only grant BM25 RRF credit where there was an actual lexical hit
            has_bm25 = (bm25_raw > 0).astype(np.float32)
            rrf_raw = has_bm25 * (alpha_bm25 / (rrf_k + bm25_ranks)) + (alpha_semantic / (rrf_k + sem_ranks))
        rrf_norm = _min_max_norm(rrf_raw)

        pers_vec = (
            self.recommender.get_personalization_vector(user_id)
            if user_id
            else np.zeros(self.n_items, dtype=np.float32)
        )
        pop_vec = self.recommender.popularity_prior

        if not effective_query:
            # Pure browse/explore mode
            base_rel = 0.65 * pers_vec + 0.35 * pop_vec if np.max(pers_vec) > 0 else pop_vec
        elif mode == "bm25":
            base_rel = bm25_norm
        elif mode == "semantic":
            base_rel = sem_norm
        else:
            # Hybrid combines RRF rank stability with normalized continuous scores
            base_rel = 0.55 * rrf_norm + 0.45 * (alpha_bm25 * bm25_norm + alpha_semantic * sem_norm)

        # Final Stage-2 Reranker Score
        w_sum = max(1e-6, (1.0 - personalization_weight - popularity_weight) if effective_query else 1.0)
        if effective_query and mode == "hybrid":
            final_scores = (
                w_sum * base_rel
                + personalization_weight * pers_vec
                + popularity_weight * pop_vec
            )
        elif effective_query:
            # Pure bm25 or pure semantic evaluation modes stay pure when requested
            final_scores = base_rel + 0.02 * pop_vec
        else:
            final_scores = base_rel

        # Filter to relevant candidates if a query was entered (exclude pure noise in bm25 mode)
        matched_indices: list[int] = []
        for i, p in enumerate(self.products):
            if effective_query and mode == "bm25" and bm25_raw[i] <= 0.0:
                continue
            if effective_query and mode == "hybrid" and bm25_raw[i] <= 0.0 and sem_raw[i] < 0.14:
                continue
            if effective_query and mode == "semantic" and sem_raw[i] < 0.14:
                continue
            matched_indices.append(i)

        # Compute facets BEFORE applying user-selected facet filters (or after query match)
        # Standard UX: facet counts reflect the query results matching other filters
        cat_counts: Counter[str] = Counter()
        brand_counts: Counter[str] = Counter()
        price_counts: Counter[str] = Counter()

        filtered_indices: list[int] = []
        for i in matched_indices:
            p = self.products[i]
            # Facet counts (computed over query matches respecting stock/rating)
            if in_stock_only and not p.in_stock:
                continue
            if min_rating is not None and p.rating < min_rating:
                continue

            cat_counts[p.category] += 1
            brand_counts[p.brand] += 1
            price_counts[_price_bucket_label(p.price)] += 1

            if category and p.category != category:
                continue
            if brand and p.brand != brand:
                continue
            if min_price is not None and p.price < min_price:
                continue
            if max_price is not None and p.price > max_price:
                continue
            filtered_indices.append(i)

        # Sort
        if sort_by == "price_asc":
            filtered_indices.sort(key=lambda i: self.products[i].price)
        elif sort_by == "price_desc":
            filtered_indices.sort(key=lambda i: -self.products[i].price)
        elif sort_by == "rating":
            filtered_indices.sort(key=lambda i: (-self.products[i].rating, -self.products[i].review_count))
        elif sort_by == "popularity":
            filtered_indices.sort(key=lambda i: -self.products[i].sales_count)
        else:
            filtered_indices.sort(key=lambda i: -float(final_scores[i]))

        t_rerank_ms = (time.perf_counter() - t_rerank_0) * 1000.0
        total_ms = (time.perf_counter() - t0) * 1000.0

        results: list[RankedProduct] = []
        for rank_pos, idx in enumerate(filtered_indices[:limit], start=1):
            p = self.products[idx]
            hits = matched_terms_list[idx]
            expl_parts = []
            if hits:
                expl_parts.append(f"Matched [{', '.join(hits[:4])}]")
            if sem_raw[idx] >= 0.32 and effective_query:
                expl_parts.append(f"Semantic {sem_raw[idx]:.2f}")
            if pers_vec[idx] >= 0.25:
                expl_parts.append("Matches your taste profile")
            if not expl_parts:
                expl_parts.append("Popular & top-rated in catalog")

            results.append(
                RankedProduct(
                    product=p,
                    rank=rank_pos,
                    scores=ScoreBreakdown(
                        bm25_score=round(float(bm25_norm[idx]), 4),
                        semantic_score=round(float(sem_raw[idx]), 4),
                        rrf_score=round(float(rrf_norm[idx]), 4),
                        personalization_score=round(float(pers_vec[idx]), 4),
                        popularity_score=round(float(pop_vec[idx]), 4),
                        final_score=round(float(final_scores[idx]), 4),
                        matched_terms=hits,
                        explanation=" · ".join(expl_parts),
                    ),
                )
            )

        price_order = ["Under $75", "$75 – $150", "$150 – $300", "$300+"]
        facets = SearchFacets(
            categories=[FacetBucket(value=k, count=v) for k, v in cat_counts.most_common()],
            brands=[FacetBucket(value=k, count=v) for k, v in brand_counts.most_common()],
            price_ranges=[FacetBucket(value=k, count=price_counts[k]) for k in price_order if price_counts[k] > 0],
        )

        return SearchResponse(
            query=raw_query,
            effective_query=effective_query,
            corrected_from=corrected_from,
            mode=mode,
            total_hits=len(filtered_indices),
            latency_ms=round(total_ms, 2),
            stage_timings_ms={
                "bm25_ms": round(t_bm25_ms, 2),
                "semantic_ms": round(t_sem_ms, 2),
                "rerank_ms": round(t_rerank_ms, 2),
            },
            results=results,
            facets=facets,
        )
