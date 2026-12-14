"""Offline evaluation suite computing NDCG, MRR, Recall, Precision, HitRate, Coverage, and Diversity."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timezone
import numpy as np

from app.data.catalog_generator import (
    build_search_benchmark_qrels,
    generate_catalog,
    generate_users_and_interactions,
)
from app.engine.bm25 import BM25Index
from app.engine.hybrid_ranker import HybridSearchRanker
from app.engine.recommender import HybridRecommender
from app.engine.semantic import SemanticEngine
from app.models import (
    EvaluationResponse,
    Product,
    RecommenderModelMetrics,
    SearchModelMetrics,
    UserEvent,
)


def _dcg_at_k(relevances: list[float], k: int) -> float:
    return sum(rel / math.log2(idx + 2) for idx, rel in enumerate(relevances[:k]))


def _ndcg_at_k(ranked_ids: list[str], qrels: dict[str, int], k: int) -> float:
    rels = [float(qrels.get(iid, 0)) for iid in ranked_ids[:k]]
    dcg = _dcg_at_k(rels, k)
    ideal_rels = sorted(qrels.values(), reverse=True)
    idcg = _dcg_at_k([float(r) for r in ideal_rels], k)
    return dcg / idcg if idcg > 0 else 0.0


def _mrr_at_k(ranked_ids: list[str], relevant_set: set[str], k: int) -> float:
    for idx, iid in enumerate(ranked_ids[:k]):
        if iid in relevant_set:
            return 1.0 / (idx + 1)
    return 0.0


def evaluate_search(
    ranker: HybridSearchRanker,
    products: list[Product],
) -> tuple[list[SearchModelMetrics], int]:
    qrels_list = build_search_benchmark_qrels(products)
    configs = [
        ("Lexical BM25+", "bm25", 0.0),
        ("Dense Semantic Vector", "semantic", 0.0),
        ("Hybrid RRF (BM25 + Semantic)", "hybrid", 0.0),
        ("Hybrid RRF + Quality Prior", "hybrid", 0.08),
    ]

    metrics_out: list[SearchModelMetrics] = []
    for label, mode, pop_w in configs:
        ndcg5, ndcg10, mrr10, rec10, prec5 = [], [], [], [], []
        for entry in qrels_list:
            q = entry["query"]
            qrels: dict[str, int] = entry["qrels"]
            rel_set = {k for k, v in qrels.items() if v > 0}
            resp = ranker.search(
                query=q,
                user_id=None,
                mode=mode,  # type: ignore[arg-type]
                personalization_weight=0.0,
                popularity_weight=pop_w,
                limit=10,
            )
            ranked_ids = [r.product.item_id for r in resp.results]
            ndcg5.append(_ndcg_at_k(ranked_ids, qrels, 5))
            ndcg10.append(_ndcg_at_k(ranked_ids, qrels, 10))
            mrr10.append(_mrr_at_k(ranked_ids, rel_set, 10))
            hits_10 = len(set(ranked_ids[:10]) & rel_set)
            hits_5 = len(set(ranked_ids[:5]) & rel_set)
            rec10.append(hits_10 / max(1, len(rel_set)))
            prec5.append(hits_5 / 5.0)

        metrics_out.append(
            SearchModelMetrics(
                model_name=label,
                ndcg_at_5=round(float(np.mean(ndcg5)), 4),
                ndcg_at_10=round(float(np.mean(ndcg10)), 4),
                mrr_at_10=round(float(np.mean(mrr10)), 4),
                recall_at_10=round(float(np.mean(rec10)), 4),
                precision_at_5=round(float(np.mean(prec5)), 4),
            )
        )
    return metrics_out, len(qrels_list)


def evaluate_recommenders(
    products: list[Product],
    semantic: SemanticEngine,
    events: list[UserEvent],
) -> list[RecommenderModelMetrics]:
    """Temporal 80/20 holdout evaluation across 4 recommendation strategies."""
    by_user: dict[str, list[UserEvent]] = defaultdict(list)
    for ev in events:
        by_user[ev.user_id].append(ev)

    train_events: list[UserEvent] = []
    test_targets: dict[str, set[str]] = {}

    for uid, evs in by_user.items():
        if len(evs) < 10:
            train_events.extend(evs)
            continue
        evs_sorted = sorted(evs, key=lambda e: e.timestamp)
        split = max(1, int(len(evs_sorted) * 0.8))
        train_part = evs_sorted[:split]
        test_part = evs_sorted[split:]
        train_items = {e.item_id for e in train_part}
        # Evaluate on unseen future items the user actually engaged with
        unseen_targets = {e.item_id for e in test_part if e.item_id not in train_items}
        train_events.extend(train_part)
        if unseen_targets:
            test_targets[uid] = unseen_targets

    eval_rec = HybridRecommender(products, semantic, train_events)
    item_idx = eval_rec.item_idx
    embeddings = semantic.item_embeddings

    strategies = [
        ("Popularity Baseline", "popularity", 1.0),
        ("Content-Based Filtering", "content", 1.0),
        ("Collaborative Filtering (SVD + Item-Item)", "cf", 1.0),
        ("Two-Stage Hybrid + MMR (λ=0.88)", "hybrid", 0.88),
    ]

    results: list[RecommenderModelMetrics] = []
    for label, strat, div_lam in strategies:
        hit_rates, recalls, ndcgs, diversities = [], [], [], []
        recommended_catalog_items: set[str] = set()

        for uid, target_set in test_targets.items():
            recs, _, _ = eval_rec.recommend_for_user(
                user_id=uid,
                limit=10,
                diversity_lambda=div_lam,
                exclude_purchased=True,
                strategy=strat,
            )
            rec_ids = [r.product.item_id for r in recs]
            recommended_catalog_items.update(rec_ids)

            hits = len(set(rec_ids) & target_set)
            hit_rates.append(1.0 if hits > 0 else 0.0)
            recalls.append(hits / max(1, len(target_set)))
            qrels = {iid: 1 for iid in target_set}
            ndcgs.append(_ndcg_at_k(rec_ids, qrels, 10))

            # Intra-list diversity = 1 - average pairwise cosine similarity
            idxs = [item_idx[iid] for iid in rec_ids if iid in item_idx]
            if len(idxs) >= 2:
                mat = embeddings[idxs]
                sim_mat = mat @ mat.T
                n = len(idxs)
                off_diag_sum = float(np.sum(sim_mat) - np.trace(sim_mat))
                avg_sim = off_diag_sum / (n * (n - 1))
                diversities.append(1.0 - avg_sim)

        coverage = len(recommended_catalog_items) / max(1, len(products))
        results.append(
            RecommenderModelMetrics(
                model_name=label,
                hit_rate_at_10=round(float(np.mean(hit_rates)), 4),
                recall_at_10=round(float(np.mean(recalls)), 4),
                ndcg_at_10=round(float(np.mean(ndcgs)), 4),
                catalog_coverage=round(coverage, 4),
                intra_list_diversity=round(float(np.mean(diversities)) if diversities else 0.0, 4),
            )
        )

    return results


def run_full_evaluation(
    products: list[Product],
    semantic: SemanticEngine,
    ranker: HybridSearchRanker,
    events: list[UserEvent],
    num_users: int,
) -> EvaluationResponse:
    search_bench, n_queries = evaluate_search(ranker, products)
    rec_bench = evaluate_recommenders(products, semantic, events)
    return EvaluationResponse(
        num_catalog_items=len(products),
        num_users=num_users,
        num_interactions=len(events),
        num_search_queries=n_queries,
        search_benchmarks=search_bench,
        recommender_benchmarks=rec_bench,
        evaluated_at=datetime.now(timezone.utc).isoformat(),
    )


if __name__ == "__main__":
    prods = generate_catalog()
    users, evs = generate_users_and_interactions(prods)
    bm25 = BM25Index(prods)
    sem = SemanticEngine(prods)
    rec = HybridRecommender(prods, sem, evs)
    rk = HybridSearchRanker(prods, bm25, sem, rec)
    report = run_full_evaluation(prods, sem, rk, evs, len(users))
    print("=== SEARCH BENCHMARKS ===")
    for s in report.search_benchmarks:
        print(s.model_dump())
    print("\n=== RECOMMENDER BENCHMARKS ===")
    for r in report.recommender_benchmarks:
        print(r.model_dump())
