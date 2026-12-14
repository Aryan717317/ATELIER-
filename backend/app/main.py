"""FastAPI service exposing Hybrid Search, Personalized Recommendations, Event Logging, and Evaluation."""

from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.data.catalog_generator import generate_catalog, generate_users_and_interactions
from app.engine.bm25 import BM25Index
from app.engine.hybrid_ranker import HybridSearchRanker
from app.engine.recommender import HybridRecommender
from app.engine.semantic import SemanticEngine
from app.eval.metrics import run_full_evaluation
from app.models import (
    EvaluationResponse,
    EventCreateRequest,
    HomeRecommendationsResponse,
    Product,
    RecommendationShelf,
    SearchMode,
    SearchResponse,
    SimilarItemsResponse,
    SortBy,
    SuggestResponse,
    UserEvent,
    UserProfileSummary,
)
from app.storage import EventStore


class DiscoveryRuntime:
    """In-memory serving container holding indexes, recommender state, and cached evaluation."""

    def __init__(self, db_path: str | Path | None = None):
        self.products = generate_catalog(seed=42, target_count=240)
        self.products_by_id: dict[str, Product] = {p.item_id: p for p in self.products}
        users, seed_events = generate_users_and_interactions(self.products, seed=42, num_users=60)
        self.users_by_id: dict[str, UserProfileSummary] = {u.user_id: u for u in users}

        resolved_db = Path(db_path) if db_path else Path(__file__).resolve().parent.parent / "data" / "interactions.db"
        self.store = EventStore(resolved_db)
        self.store.seed_if_empty(seed_events)
        all_events = self.store.load_all_events()

        self.bm25 = BM25Index(self.products)
        self.semantic = SemanticEngine(self.products)
        self.recommender = HybridRecommender(self.products, self.semantic, all_events)
        self.ranker = HybridSearchRanker(self.products, self.bm25, self.semantic, self.recommender)
        self._sync_user_summaries()
        self.cached_eval: EvaluationResponse | None = None

    def _sync_user_summaries(self) -> None:
        for uid, summary in self.users_by_id.items():
            evs = self.recommender.user_events.get(uid, [])
            summary.interaction_count = len(evs)
            summary.recent_events = list(reversed(evs[-12:]))

    def record_event(self, req: EventCreateRequest) -> UserEvent:
        if req.item_id not in self.products_by_id:
            raise HTTPException(status_code=404, detail=f"Unknown item_id: {req.item_id}")
        ev = UserEvent(
            user_id=req.user_id,
            item_id=req.item_id,
            event_type=req.event_type,
            timestamp=datetime.now(timezone.utc).isoformat(),
            query=req.query,
        )
        self.store.append_event(ev)
        self.recommender.add_event(ev)
        if req.user_id in self.users_by_id:
            self._sync_user_summaries()
        return ev

    def reset_user(self, user_id: str) -> UserProfileSummary:
        if user_id not in self.users_by_id:
            raise HTTPException(status_code=404, detail=f"Unknown user_id: {user_id}")
        self.store.clear_user_events(user_id)
        self.recommender.user_events[user_id] = []
        self._sync_user_summaries()
        return self.users_by_id[user_id]

    def get_evaluation(self, force_refresh: bool = False) -> EvaluationResponse:
        if self.cached_eval is None or force_refresh:
            all_events = [ev for evs in self.recommender.user_events.values() for ev in evs]
            self.cached_eval = run_full_evaluation(
                self.products,
                self.semantic,
                self.ranker,
                all_events,
                len(self.users_by_id),
            )
        return self.cached_eval


def create_app(db_path: str | Path | None = None) -> FastAPI:
    runtime_box: dict[str, DiscoveryRuntime] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        target_db = db_path or os.environ.get("ATELIER_DB_PATH")
        runtime_box["rt"] = DiscoveryRuntime(db_path=target_db)
        yield

    app = FastAPI(
        title="Atelier Hybrid Search & Recommender API",
        version="0.1.0",
        description="End-to-end BM25+ + Dense Semantic Search + SVD Collaborative Filtering & MMR Recommender",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_rt() -> DiscoveryRuntime:
        if "rt" not in runtime_box:
            runtime_box["rt"] = DiscoveryRuntime(db_path=db_path)
        return runtime_box["rt"]

    @app.get("/api/health")
    def health():
        rt = get_rt()
        return {
            "status": "ok",
            "catalog_size": len(rt.products),
            "users": len(rt.users_by_id),
            "total_events": sum(len(v) for v in rt.recommender.user_events.values()),
        }

    @app.get("/api/search", response_model=SearchResponse)
    def search_items(
        q: str = Query(default="", description="Search query string"),
        user_id: str | None = Query(default=None),
        mode: SearchMode = Query(default="hybrid"),
        alpha_bm25: float = Query(default=0.45, ge=0.0, le=1.0),
        alpha_semantic: float = Query(default=0.55, ge=0.0, le=1.0),
        personalization_weight: float = Query(default=0.18, ge=0.0, le=0.8),
        category: str | None = Query(default=None),
        brand: str | None = Query(default=None),
        min_price: float | None = Query(default=None, ge=0.0),
        max_price: float | None = Query(default=None, ge=0.0),
        min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
        in_stock_only: bool = Query(default=False),
        sort_by: SortBy = Query(default="relevance"),
        limit: int = Query(default=24, ge=1, le=100),
    ):
        rt = get_rt()
        return rt.ranker.search(
            query=q,
            user_id=user_id,
            mode=mode,
            alpha_bm25=alpha_bm25,
            alpha_semantic=alpha_semantic,
            personalization_weight=personalization_weight,
            category=category,
            brand=brand,
            min_price=min_price,
            max_price=max_price,
            min_rating=min_rating,
            in_stock_only=in_stock_only,
            sort_by=sort_by,
            limit=limit,
        )

    @app.get("/api/suggest", response_model=SuggestResponse)
    def suggest(q: str = Query(default=""), limit: int = Query(default=6, ge=1, le=12)):
        return get_rt().ranker.suggest(q, limit=limit)

    @app.get("/api/items/{item_id}", response_model=Product)
    def get_item(item_id: str):
        p = get_rt().products_by_id.get(item_id)
        if not p:
            raise HTTPException(status_code=404, detail="Item not found")
        return p

    @app.get("/api/recommend/home", response_model=HomeRecommendationsResponse)
    def recommend_home(
        user_id: str = Query(default="user_001"),
        diversity_lambda: float = Query(default=0.88, ge=0.1, le=1.0),
        limit: int = Query(default=8, ge=2, le=24),
    ):
        t0 = time.perf_counter()
        rt = get_rt()
        for_you, is_cold_start, taste_tags = rt.recommender.recommend_for_user(
            user_id=user_id,
            limit=limit,
            diversity_lambda=diversity_lambda,
            strategy="hybrid",
        )
        trending, _, _ = rt.recommender.recommend_for_user(
            user_id=user_id,
            limit=limit,
            diversity_lambda=0.65,
            strategy="popularity",
        )
        shelves = [
            RecommendationShelf(
                shelf_id="for_you",
                title="Curated For Your Taste" if not is_cold_start else "Editor's Popular Picks (Cold-Start)",
                subtitle=(
                    "Two-stage SVD Collaborative Filtering + Dense Content Profile + MMR Diversification"
                    if not is_cold_start
                    else "Zero interaction history yet — click or cart objects below to adapt live"
                ),
                strategy="hybrid_mmr" if not is_cold_start else "cold_start_popularity",
                items=for_you,
            ),
            RecommendationShelf(
                shelf_id="trending",
                title="Studio Bestsellers & High-Rated",
                subtitle="Bayesian rating smoothed across verified purchases and stock availability",
                strategy="popularity_prior",
                items=trending,
            ),
        ]

        # If the user has recent activity, add a dedicated "Inspired By Your Latest Object" shelf
        user_evs = rt.recommender.user_events.get(user_id, [])
        if user_evs:
            latest_item_id = user_evs[-1].item_id
            latest_prod = rt.products_by_id.get(latest_item_id)
            if latest_prod:
                sim_items, _ = rt.recommender.recommend_similar(latest_item_id, limit=min(6, limit))
                shelves.append(
                    RecommendationShelf(
                        shelf_id="recent_anchor",
                        title=f"Inspired by {latest_prod.title}",
                        subtitle="Item-to-item embedding similarity blended with collaborative co-occurrence",
                        strategy="item_to_item",
                        items=sim_items,
                    )
                )

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return HomeRecommendationsResponse(
            user_id=user_id,
            is_cold_start=is_cold_start,
            inferred_taste_tags=taste_tags,
            latency_ms=latency_ms,
            shelves=shelves,
        )

    @app.get("/api/recommend/similar/{item_id}", response_model=SimilarItemsResponse)
    def recommend_similar(item_id: str, limit: int = Query(default=6, ge=1, le=16)):
        t0 = time.perf_counter()
        rt = get_rt()
        anchor = rt.products_by_id.get(item_id)
        if not anchor:
            raise HTTPException(status_code=404, detail="Item not found")
        similar_items, frequently_paired = rt.recommender.recommend_similar(item_id, limit=limit)
        return SimilarItemsResponse(
            anchor_item=anchor,
            similar_items=similar_items,
            frequently_paired=frequently_paired,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    @app.get("/api/users", response_model=list[UserProfileSummary])
    def list_users(limit: int = Query(default=12, ge=1, le=70)):
        rt = get_rt()
        rt._sync_user_summaries()
        # Surface cold-start + the named rich personas first
        ordered = list(rt.users_by_id.values())
        return ordered[:limit]

    @app.post("/api/events", response_model=UserEvent)
    def log_event(req: EventCreateRequest):
        return get_rt().record_event(req)

    @app.post("/api/users/{user_id}/reset", response_model=UserProfileSummary)
    def reset_user_history(user_id: str):
        return get_rt().reset_user(user_id)

    @app.get("/api/evaluate", response_model=EvaluationResponse)
    def evaluate(refresh: bool = Query(default=False)):
        return get_rt().get_evaluation(force_refresh=refresh)

    static_env = os.environ.get("ATELIER_STATIC_DIR")
    default_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    static_dir = Path(static_env) if static_env else default_dist
    if static_dir.is_dir() and (static_dir / "index.html").is_file():
        assets_dir = static_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = (static_dir / full_path).resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(static_dir.resolve()):
                return FileResponse(candidate)
            return FileResponse(static_dir / "index.html")

    return app


app = create_app()
