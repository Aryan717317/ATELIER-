import type {
  EvaluationResponse,
  EventType,
  HomeRecommendationsResponse,
  SearchMode,
  SearchResponse,
  SimilarItemsResponse,
  SortBy,
  SuggestResponse,
  UserEvent,
  UserProfileSummary,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") || "/api";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export interface SearchParams {
  q: string;
  user_id?: string;
  mode?: SearchMode;
  alpha_bm25?: number;
  alpha_semantic?: number;
  personalization_weight?: number;
  category?: string | null;
  brand?: string | null;
  min_price?: number | null;
  max_price?: number | null;
  min_rating?: number | null;
  in_stock_only?: boolean;
  sort_by?: SortBy;
  limit?: number;
}

export const api = {
  search(params: SearchParams): Promise<SearchResponse> {
    const sp = new URLSearchParams();
    sp.set("q", params.q);
    if (params.user_id) sp.set("user_id", params.user_id);
    if (params.mode) sp.set("mode", params.mode);
    if (params.alpha_bm25 !== undefined) sp.set("alpha_bm25", String(params.alpha_bm25));
    if (params.alpha_semantic !== undefined) sp.set("alpha_semantic", String(params.alpha_semantic));
    if (params.personalization_weight !== undefined)
      sp.set("personalization_weight", String(params.personalization_weight));
    if (params.category) sp.set("category", params.category);
    if (params.brand) sp.set("brand", params.brand);
    if (params.min_price !== undefined && params.min_price !== null)
      sp.set("min_price", String(params.min_price));
    if (params.max_price !== undefined && params.max_price !== null)
      sp.set("max_price", String(params.max_price));
    if (params.min_rating !== undefined && params.min_rating !== null)
      sp.set("min_rating", String(params.min_rating));
    if (params.in_stock_only) sp.set("in_stock_only", "true");
    if (params.sort_by) sp.set("sort_by", params.sort_by);
    if (params.limit) sp.set("limit", String(params.limit));
    return req<SearchResponse>(`/search?${sp.toString()}`);
  },

  suggest(q: string): Promise<SuggestResponse> {
    const sp = new URLSearchParams({ q, limit: "6" });
    return req<SuggestResponse>(`/suggest?${sp.toString()}`);
  },

  recommendHome(userId: string, diversityLambda = 0.84): Promise<HomeRecommendationsResponse> {
    const sp = new URLSearchParams({
      user_id: userId,
      diversity_lambda: String(diversityLambda),
      limit: "8",
    });
    return req<HomeRecommendationsResponse>(`/recommend/home?${sp.toString()}`);
  },

  recommendSimilar(itemId: string): Promise<SimilarItemsResponse> {
    return req<SimilarItemsResponse>(`/recommend/similar/${encodeURIComponent(itemId)}?limit=6`);
  },

  listUsers(): Promise<UserProfileSummary[]> {
    return req<UserProfileSummary[]>("/users?limit=12");
  },

  logEvent(userId: string, itemId: string, eventType: EventType, query?: string): Promise<UserEvent> {
    return req<UserEvent>("/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_id: userId,
        item_id: itemId,
        event_type: eventType,
        query: query ?? null,
      }),
    });
  },

  resetUser(userId: string): Promise<UserProfileSummary> {
    return req<UserProfileSummary>(`/users/${encodeURIComponent(userId)}/reset`, {
      method: "POST",
    });
  },

  evaluate(refresh = false): Promise<EvaluationResponse> {
    return req<EvaluationResponse>(`/evaluate?refresh=${refresh}`);
  },
};
