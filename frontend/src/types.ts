export type EventType = "view" | "cart" | "purchase" | "search_click";
export type SearchMode = "hybrid" | "bm25" | "semantic";
export type SortBy = "relevance" | "price_asc" | "price_desc" | "rating" | "popularity";

export interface Product {
  item_id: string;
  title: string;
  brand: string;
  category: string;
  subcategory: string;
  price: number;
  rating: number;
  review_count: number;
  sales_count: number;
  in_stock: boolean;
  colorway: string;
  material: string;
  tags: string[];
  description: string;
  created_days_ago: number;
  visual_motif: string;
  accent_hex: string;
}

export interface ScoreBreakdown {
  bm25_score: number;
  semantic_score: number;
  rrf_score: number;
  personalization_score: number;
  popularity_score: number;
  final_score: number;
  matched_terms: string[];
  explanation: string;
}

export interface RankedProduct {
  product: Product;
  rank: number;
  scores: ScoreBreakdown;
}

export interface FacetBucket {
  value: string;
  count: number;
}

export interface SearchFacets {
  categories: FacetBucket[];
  brands: FacetBucket[];
  price_ranges: FacetBucket[];
}

export interface SearchResponse {
  query: string;
  effective_query: string;
  corrected_from: string | null;
  mode: SearchMode;
  total_hits: number;
  latency_ms: number;
  stage_timings_ms: Record<string, number>;
  results: RankedProduct[];
  facets: SearchFacets;
}

export interface SuggestResponse {
  query: string;
  completions: string[];
  matching_categories: string[];
  top_items: Product[];
}

export interface RecommendationShelf {
  shelf_id: string;
  title: string;
  subtitle: string;
  strategy: string;
  items: RankedProduct[];
}

export interface HomeRecommendationsResponse {
  user_id: string;
  is_cold_start: boolean;
  inferred_taste_tags: string[];
  latency_ms: number;
  shelves: RecommendationShelf[];
}

export interface SimilarItemsResponse {
  anchor_item: Product;
  similar_items: RankedProduct[];
  frequently_paired: RankedProduct[];
  latency_ms: number;
}

export interface UserEvent {
  user_id: string;
  item_id: string;
  event_type: EventType;
  timestamp: string;
  query: string | null;
}

export interface UserProfileSummary {
  user_id: string;
  name: string;
  persona: string;
  description: string;
  preferred_categories: string[];
  price_affinity: string;
  interaction_count: number;
  recent_events: UserEvent[];
}

export interface SearchModelMetrics {
  model_name: string;
  ndcg_at_5: number;
  ndcg_at_10: number;
  mrr_at_10: number;
  recall_at_10: number;
  precision_at_5: number;
}

export interface RecommenderModelMetrics {
  model_name: string;
  hit_rate_at_10: number;
  recall_at_10: number;
  ndcg_at_10: number;
  catalog_coverage: number;
  intra_list_diversity: number;
}

export interface EvaluationResponse {
  num_catalog_items: number;
  num_users: number;
  num_interactions: number;
  num_search_queries: number;
  search_benchmarks: SearchModelMetrics[];
  recommender_benchmarks: RecommenderModelMetrics[];
  evaluated_at: string;
}
