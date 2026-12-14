"""Pydantic schemas for catalog items, search, recommendations, events, and evaluation."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


EventType = Literal["view", "cart", "purchase", "search_click"]
SearchMode = Literal["hybrid", "bm25", "semantic"]
SortBy = Literal["relevance", "price_asc", "price_desc", "rating", "popularity"]


class Product(BaseModel):
    item_id: str
    title: str
    brand: str
    category: str
    subcategory: str
    price: float
    rating: float
    review_count: int
    sales_count: int
    in_stock: bool
    colorway: str
    material: str
    tags: list[str]
    description: str
    created_days_ago: int
    visual_motif: str = "cylinder"
    accent_hex: str = "#D94E28"


class ScoreBreakdown(BaseModel):
    bm25_score: float = 0.0
    semantic_score: float = 0.0
    rrf_score: float = 0.0
    personalization_score: float = 0.0
    popularity_score: float = 0.0
    final_score: float = 0.0
    matched_terms: list[str] = Field(default_factory=list)
    explanation: str = ""


class RankedProduct(BaseModel):
    product: Product
    rank: int
    scores: ScoreBreakdown


class FacetBucket(BaseModel):
    value: str
    count: int


class SearchFacets(BaseModel):
    categories: list[FacetBucket]
    brands: list[FacetBucket]
    price_ranges: list[FacetBucket]


class SearchResponse(BaseModel):
    query: str
    effective_query: str
    corrected_from: str | None = None
    mode: SearchMode
    total_hits: int
    latency_ms: float
    stage_timings_ms: dict[str, float]
    results: list[RankedProduct]
    facets: SearchFacets


class SuggestResponse(BaseModel):
    query: str
    completions: list[str]
    matching_categories: list[str]
    top_items: list[Product]


class RecommendationShelf(BaseModel):
    shelf_id: str
    title: str
    subtitle: str
    strategy: str
    items: list[RankedProduct]


class HomeRecommendationsResponse(BaseModel):
    user_id: str
    is_cold_start: bool
    inferred_taste_tags: list[str]
    latency_ms: float
    shelves: list[RecommendationShelf]


class SimilarItemsResponse(BaseModel):
    anchor_item: Product
    similar_items: list[RankedProduct]
    frequently_paired: list[RankedProduct]
    latency_ms: float


class UserEvent(BaseModel):
    user_id: str
    item_id: str
    event_type: EventType
    timestamp: str
    query: str | None = None


class EventCreateRequest(BaseModel):
    user_id: str
    item_id: str
    event_type: EventType
    query: str | None = None


class UserProfileSummary(BaseModel):
    user_id: str
    name: str
    persona: str
    description: str
    preferred_categories: list[str]
    price_affinity: str
    interaction_count: int
    recent_events: list[UserEvent]


class SearchModelMetrics(BaseModel):
    model_name: str
    ndcg_at_5: float
    ndcg_at_10: float
    mrr_at_10: float
    recall_at_10: float
    precision_at_5: float


class RecommenderModelMetrics(BaseModel):
    model_name: str
    hit_rate_at_10: float
    recall_at_10: float
    ndcg_at_10: float
    catalog_coverage: float
    intra_list_diversity: float


class EvaluationResponse(BaseModel):
    num_catalog_items: int
    num_users: int
    num_interactions: int
    num_search_queries: int
    search_benchmarks: list[SearchModelMetrics]
    recommender_benchmarks: list[RecommenderModelMetrics]
    evaluated_at: str
