"""Two-stage Hybrid Recommender: Collaborative Filtering (SVD + Item-Item), Content Profile, Cold-Start, and MMR."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize

from app.engine.semantic import SemanticEngine
from app.models import Product, RankedProduct, ScoreBreakdown, UserEvent

EVENT_WEIGHTS: dict[str, float] = {
    "view": 1.0,
    "search_click": 1.5,
    "cart": 3.0,
    "purchase": 5.0,
}


def mmr_rerank(
    candidate_indices: list[int],
    relevance_scores: np.ndarray,
    embeddings: np.ndarray,
    k: int,
    diversity_lambda: float = 0.84,
) -> list[int]:
    """Maximal Marginal Relevance (MMR) reranking to balance relevance and catalog diversity."""
    if not candidate_indices or k <= 0:
        return []
    cand_rel = np.array([float(relevance_scores[i]) for i in candidate_indices], dtype=np.float32)
    r_min, r_max = float(np.min(cand_rel)), float(np.max(cand_rel))
    span = max(1e-6, r_max - r_min)
    norm_rel = {idx: float((relevance_scores[idx] - r_min) / span) for idx in candidate_indices}

    selected: list[int] = []
    remaining = list(candidate_indices)

    while remaining and len(selected) < k:
        if not selected or diversity_lambda >= 0.999:
            best = max(remaining, key=lambda idx: norm_rel[idx])
        else:
            sel_embs = embeddings[selected]  # shape: (m, d)
            best = remaining[0]
            best_val = -1e9
            for idx in remaining:
                rel = norm_rel[idx]
                sims = sel_embs @ embeddings[idx]
                max_sim = float(np.max(sims))
                mmr_score = diversity_lambda * rel - (1.0 - diversity_lambda) * max_sim
                if mmr_score > best_val:
                    best_val = mmr_score
                    best = idx
        selected.append(best)
        remaining.remove(best)
    return selected


class HybridRecommender:
    """
    Combines:
      1. Matrix Factorization Collaborative Filtering (TruncatedSVD over User x Item implicit matrix)
      2. Item-Item Co-occurrence Cosine Similarity (for fast fold-in and 'Frequently Paired With')
      3. Dense Content-Based User Profile (exponentially decayed item embeddings)
      4. Bayesian Popularity Prior + Cold-Start Fallback
      5. Stage-2 MMR Diversification
    """

    def __init__(
        self,
        products: list[Product],
        semantic_engine: SemanticEngine,
        events: list[UserEvent],
        n_factors: int = 8,
    ):
        self.products = products
        self.semantic = semantic_engine
        self.embeddings = semantic_engine.item_embeddings
        self.n_items = len(products)
        self.item_idx: dict[str, int] = {p.item_id: i for i, p in enumerate(products)}

        # Precompute popularity + Bayesian smoothed rating prior in [0, 1]
        max_log_sales = max((math.log1p(p.sales_count) for p in products), default=1.0)
        self.popularity_prior = np.zeros(self.n_items, dtype=np.float32)
        for i, p in enumerate(products):
            sales_norm = math.log1p(p.sales_count) / max(1e-6, max_log_sales)
            # Bayesian rating centered around 4.3 with prior weight m=15
            bayes_rating = (p.rating * p.review_count + 4.3 * 15.0) / (p.review_count + 15.0)
            rating_norm = np.clip((bayes_rating - 3.5) / 1.5, 0.0, 1.0)
            stock_mult = 1.0 if p.in_stock else 0.35
            self.popularity_prior[i] = float((0.6 * sales_norm + 0.4 * rating_norm) * stock_mult)

        self.user_events: dict[str, list[UserEvent]] = defaultdict(list)
        for ev in events:
            if ev.item_id in self.item_idx:
                self.user_events[ev.user_id].append(ev)
        for uid in self.user_events:
            self.user_events[uid].sort(key=lambda e: e.timestamp)

        self.n_factors = n_factors
        self._fit_collaborative_model()

    def _fit_collaborative_model(self) -> None:
        """Fit TruncatedSVD latent factor model and Item-Item cosine matrix on interaction logs."""
        train_users = [uid for uid, evs in self.user_events.items() if evs]
        self.user_row: dict[str, int] = {uid: r for r, uid in enumerate(train_users)}

        rows, cols, vals = [], [], []
        ref_time = datetime(2026, 12, 13, 0, 0, 0, tzinfo=timezone.utc)

        for r, uid in enumerate(train_users):
            item_acc: dict[int, float] = defaultdict(float)
            for ev in self.user_events[uid]:
                c = self.item_idx[ev.item_id]
                w = EVENT_WEIGHTS.get(ev.event_type, 1.0)
                try:
                    dt = datetime.fromisoformat(ev.timestamp.replace("Z", "+00:00"))
                    age_days = max(0.0, (ref_time - dt).total_seconds() / 86400.0)
                except ValueError:
                    age_days = 10.0
                decay = math.exp(-0.025 * min(age_days, 120.0))
                item_acc[c] += w * decay
            for c, val in item_acc.items():
                rows.append(r)
                cols.append(c)
                vals.append(math.log1p(val))

        if len(train_users) >= 3 and vals:
            mat = csr_matrix((vals, (rows, cols)), shape=(len(train_users), self.n_items), dtype=np.float32)
            # Item-Item Cosine Similarity from normalized item interaction vectors
            item_user_norm = normalize(mat.T, axis=1)
            self.cf_item_sim = (item_user_norm @ item_user_norm.T).toarray().astype(np.float32)
            np.fill_diagonal(self.cf_item_sim, 0.0)

            k = min(self.n_factors, min(mat.shape) - 1)
            if k >= 2:
                svd = TruncatedSVD(n_components=k, random_state=42)
                self.svd_model = svd
                user_factors = svd.fit_transform(mat)  # (U, k)
                self.item_factors = svd.components_.T  # (I, k)
                self.svd_scores_cache = user_factors @ self.item_factors.T
            else:
                self.svd_model = None
                self.item_factors = None
                self.svd_scores_cache = None
        else:
            self.cf_item_sim = np.zeros((self.n_items, self.n_items), dtype=np.float32)
            self.svd_model = None
            self.item_factors = None
            self.svd_scores_cache = None

    def add_event(self, ev: UserEvent) -> None:
        """Append a live interaction event so subsequent searches and recs adapt immediately."""
        if ev.item_id not in self.item_idx:
            return
        self.user_events[ev.user_id].append(ev)
        # Keep chronological order
        if len(self.user_events[ev.user_id]) > 200:
            self.user_events[ev.user_id] = self.user_events[ev.user_id][-200:]

    def _build_user_signals(self, user_id: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str], set[int]]:
        """
        Compute live per-item affinity signals for a user:
          - cf_scores: Collaborative Filtering score in [0, 1]
          - content_scores: Dense Content Embedding cosine score in [0, 1]
          - anchor_indices: Recent high-intent item indices for explanations
          - taste_tags: Top inferred tag preferences
          - purchased_indices: Items already purchased (deprioritized on discovery shelves)
        """
        events = self.user_events.get(user_id, [])
        if not events:
            zeros = np.zeros(self.n_items, dtype=np.float32)
            return zeros, zeros, zeros, [], set()

        item_weights = np.zeros(self.n_items, dtype=np.float32)
        purchased: set[int] = set()
        tag_counts: Counter[str] = Counter()

        # Exponential recency decay over chronological sequence (latest events weighted highest)
        n_ev = len(events)
        for pos, ev in enumerate(events):
            idx = self.item_idx.get(ev.item_id)
            if idx is None:
                continue
            w = EVENT_WEIGHTS.get(ev.event_type, 1.0)
            recency = math.exp(-0.08 * (n_ev - 1 - pos))
            eff_w = w * recency
            item_weights[idx] += eff_w
            if ev.event_type == "purchase":
                purchased.add(idx)
            for tag in self.products[idx].tags[:5]:
                tag_counts[tag] += eff_w

        # 1. Content-based user profile vector
        profile_vec = item_weights @ self.embeddings
        norm = float(np.linalg.norm(profile_vec))
        if norm > 1e-8:
            profile_vec = profile_vec / norm
        content_scores = np.clip(self.embeddings @ profile_vec, 0.0, 1.0)

        # 2. Collaborative Filtering score: blend matrix factorization fold-in + item-item CF
        log_vec = np.log1p(item_weights)
        item_cf = self.cf_item_sim @ log_vec
        if self.svd_model is not None and self.item_factors is not None:
            # Fold-in user vector dynamically so live clicks immediately influence SVD CF!
            u_latent = self.svd_model.transform(csr_matrix(log_vec.reshape(1, -1)))[0]
            mf_raw = self.item_factors @ u_latent
            cf_raw = 0.65 * mf_raw + 0.35 * item_cf
        else:
            cf_raw = item_cf

        # Zero out already-seen items before scaling so unseen CF recommendations keep full dynamic range
        unseen_mask = item_weights <= 0
        cf_unseen = np.where(unseen_mask, np.maximum(cf_raw, 0.0), 0.0)
        cf_max = float(np.max(cf_unseen)) if np.max(cf_unseen) > 1e-6 else 1.0
        cf_scores = np.clip(np.maximum(cf_raw, 0.0) / cf_max, 0.0, 1.0)

        taste_tags = [tag for tag, _ in tag_counts.most_common(6)]
        return cf_scores, content_scores, item_weights, taste_tags, purchased

    def get_personalization_vector(self, user_id: str) -> np.ndarray:
        """Unified [0, 1] personalization affinity vector used by Search Reranker."""
        events = self.user_events.get(user_id, [])
        if not events:
            return np.zeros(self.n_items, dtype=np.float32)
        cf_scores, content_scores, _, _, _ = self._build_user_signals(user_id)
        confidence = min(1.0, 0.60 + 0.20 * (len(events) - 1))
        cf_w = 0.45 if len(events) >= 4 else 0.25
        return confidence * (cf_w * cf_scores + (1.0 - cf_w) * content_scores)

    def recommend_for_user(
        self,
        user_id: str,
        limit: int = 12,
        diversity_lambda: float = 0.88,
        exclude_purchased: bool = True,
        strategy: str = "hybrid",
    ) -> tuple[list[RankedProduct], bool, list[str]]:
        """
        Generate top-K recommendations using Two-Stage Retrieval + Scoring + MMR Diversification.
        Supports strategy='hybrid' | 'cf' | 'content' | 'popularity' (for evaluation & comparison).
        """
        events = self.user_events.get(user_id, [])
        is_cold_start = len(events) == 0

        if is_cold_start or strategy == "popularity":
            scores = self.popularity_prior.copy()
            taste_tags = ["bestseller", "high-rated", "curated"] if is_cold_start else []
            purchased: set[int] = set()
            cf_scores = np.zeros(self.n_items, dtype=np.float32)
            content_scores = np.zeros(self.n_items, dtype=np.float32)
            item_weights = np.zeros(self.n_items, dtype=np.float32)
        else:
            cf_scores, content_scores, item_weights, taste_tags, purchased = self._build_user_signals(user_id)
            if strategy == "cf":
                scores = 0.88 * cf_scores + 0.12 * self.popularity_prior
            elif strategy == "content":
                scores = 0.88 * content_scores + 0.12 * self.popularity_prior
            else:
                conf = min(1.0, 0.65 + 0.15 * (len(events) - 1))
                cf_w = 0.28 if len(events) >= 4 else 0.15
                pers = cf_w * cf_scores + (1.0 - cf_w) * content_scores
                scores = conf * (0.88 * pers + 0.12 * self.popularity_prior) + (1.0 - conf) * self.popularity_prior

        # Candidate pool filtering (exclude out-of-stock or already purchased if requested)
        candidates = [
            i for i in range(self.n_items)
            if self.products[i].in_stock and (not exclude_purchased or i not in purchased)
        ]
        # Stage 1: top 60 candidates by raw relevance
        candidates.sort(key=lambda idx: float(scores[idx]), reverse=True)
        stage1 = candidates[: min(60, len(candidates))]

        # Stage 2: MMR diversification
        selected = mmr_rerank(stage1, scores, self.embeddings, k=limit, diversity_lambda=diversity_lambda)

        # Find top anchor item for explanation
        top_anchor_idx = int(np.argmax(item_weights)) if np.max(item_weights) > 0 else None

        ranked: list[RankedProduct] = []
        for rank_pos, idx in enumerate(selected, start=1):
            p = self.products[idx]
            if is_cold_start:
                expl = f"Trending in {p.category} ({p.rating}★ across {p.review_count} reviews)"
            elif top_anchor_idx is not None:
                # Find the interacted item most similar to this recommendation
                anchor_candidates = np.where(item_weights > 0)[0]
                best_anchor = int(max(
                    anchor_candidates,
                    key=lambda a: float(self.embeddings[a] @ self.embeddings[idx]) * float(item_weights[a]),
                ))
                anchor_title = self.products[best_anchor].title
                expl = f"Because you engaged with {anchor_title}"
            else:
                expl = "Matched to your active session profile"

            ranked.append(
                RankedProduct(
                    product=p,
                    rank=rank_pos,
                    scores=ScoreBreakdown(
                        personalization_score=round(float(0.54 * cf_scores[idx] + 0.46 * content_scores[idx]), 4),
                        semantic_score=round(float(content_scores[idx]), 4),
                        bm25_score=round(float(cf_scores[idx]), 4),  # CF signal stored cleanly in breakdown
                        popularity_score=round(float(self.popularity_prior[idx]), 4),
                        final_score=round(float(scores[idx]), 4),
                        explanation=expl,
                    ),
                )
            )
        return ranked, is_cold_start, taste_tags

    def recommend_similar(self, item_id: str, limit: int = 8) -> tuple[list[RankedProduct], list[RankedProduct]]:
        """
        Return two complementary item-to-item lists:
          1. similar_items: Content embedding + CF similarity (substitutes & close matches)
          2. frequently_paired: Collaborative co-occurrence across different subcategories (complements)
        """
        idx = self.item_idx.get(item_id)
        if idx is None:
            return [], []

        anchor = self.products[idx]
        content_sim = np.clip(self.embeddings @ self.embeddings[idx], 0.0, 1.0)
        cf_sim = np.clip(self.cf_item_sim[idx], 0.0, 1.0)

        sim_scores = 0.65 * content_sim + 0.35 * cf_sim
        sim_scores[idx] = -1.0

        sim_indices = sorted(
            [i for i in range(self.n_items) if i != idx and self.products[i].in_stock],
            key=lambda i: float(sim_scores[i]),
            reverse=True,
        )[:limit]

        similar_items = [
            RankedProduct(
                product=self.products[i],
                rank=r,
                scores=ScoreBreakdown(
                    semantic_score=round(float(content_sim[i]), 4),
                    personalization_score=round(float(cf_sim[i]), 4),
                    popularity_score=round(float(self.popularity_prior[i]), 4),
                    final_score=round(float(sim_scores[i]), 4),
                    explanation=f"High content ({content_sim[i]:.2f}) & co-view ({cf_sim[i]:.2f}) similarity",
                ),
            )
            for r, i in enumerate(sim_indices, start=1)
        ]

        # Frequently paired: prioritize cross-subcategory collaborative co-occurrence + category synergy
        pair_scores = np.zeros(self.n_items, dtype=np.float32)
        for i in range(self.n_items):
            if i == idx or not self.products[i].in_stock:
                pair_scores[i] = -1.0
                continue
            p = self.products[i]
            cross_sub = 1.25 if p.subcategory != anchor.subcategory else 0.45
            same_cat = 0.15 if p.category == anchor.category else 0.0
            pair_scores[i] = (0.70 * cf_sim[i] + 0.20 * self.popularity_prior[i] + same_cat) * cross_sub

        pair_indices = sorted(
            [i for i in range(self.n_items) if i != idx and self.products[i].in_stock],
            key=lambda i: float(pair_scores[i]),
            reverse=True,
        )[: min(6, limit)]

        frequently_paired = [
            RankedProduct(
                product=self.products[i],
                rank=r,
                scores=ScoreBreakdown(
                    personalization_score=round(float(cf_sim[i]), 4),
                    semantic_score=round(float(content_sim[i]), 4),
                    popularity_score=round(float(self.popularity_prior[i]), 4),
                    final_score=round(float(pair_scores[i]), 4),
                    explanation=f"Frequently purchased alongside {anchor.subcategory}",
                ),
            )
            for r, i in enumerate(pair_indices, start=1)
        ]

        return similar_items, frequently_paired
