import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  ArrowRight,
  Compass,
  FlaskConical,
  RotateCcw,
  Search,
  ShoppingBag,
  Sliders,
  Sparkles,
  User,
  X,
} from "lucide-react";
import { api } from "./api";
import { EvaluationLab } from "./components/EvaluationLab";
import { ProductCard } from "./components/ProductCard";
import { ProductDrawer } from "./components/ProductDrawer";
import type {
  EventType,
  HomeRecommendationsResponse,
  SearchMode,
  SearchResponse,
  SortBy,
  SuggestResponse,
  UserProfileSummary,
} from "./types";

const EXAMPLE_QUERIES = [
  "quiet headphones for airplane travel",
  "warm ambient bedside glow",
  "mechanical keyboard tactile",
  "pour over coffee kit",
  "headphnes",
];

export function App() {
  const [tab, setTab] = useState<"discover" | "eval">("discover");

  // User & Session state
  const [users, setUsers] = useState<UserProfileSummary[]>([]);
  const [activeUserId, setActiveUserId] = useState<string>("user_001");
  const [sessionCartCount, setSessionCartCount] = useState<number>(0);
  const [toast, setToast] = useState<string | null>(null);

  // Search & Tuning state
  const [queryInput, setQueryInput] = useState<string>("");
  const [activeQuery, setActiveQuery] = useState<string>("");
  const [mode, setMode] = useState<SearchMode>("hybrid");
  const [sortBy, setSortBy] = useState<SortBy>("relevance");
  const [alphaSemantic, setAlphaSemantic] = useState<number>(0.55);
  const [personalizationWeight, setPersonalizationWeight] = useState<number>(0.18);
  const [diversityLambda, setDiversityLambda] = useState<number>(0.88);
  const [showTuning, setShowTuning] = useState<boolean>(false);

  // Facet filters
  const [categoryFilter, setCategoryFilter] = useState<string | null>(null);
  const [brandFilter, setBrandFilter] = useState<string | null>(null);
  const [priceBucketFilter, setPriceBucketFilter] = useState<string | null>(null);
  const [minRating, setMinRating] = useState<number | null>(null);
  const [inStockOnly, setInStockOnly] = useState<boolean>(false);

  // Typeahead
  const [suggestions, setSuggestions] = useState<SuggestResponse | null>(null);
  const [showSuggest, setShowSuggest] = useState<boolean>(false);
  const searchBoxRef = useRef<HTMLDivElement>(null);

  // Data state
  const [searchResp, setSearchResp] = useState<SearchResponse | null>(null);
  const [homeRecs, setHomeRecs] = useState<HomeRecommendationsResponse | null>(null);
  const [loadingSearch, setLoadingSearch] = useState<boolean>(false);
  const [loadingHome, setLoadingHome] = useState<boolean>(false);
  const [inspectItemId, setInspectItemId] = useState<string | null>(null);

  const activeUser = useMemo(
    () => users.find((u) => u.user_id === activeUserId) ?? null,
    [users, activeUserId]
  );

  const isSearchView =
    activeQuery.trim().length > 0 ||
    categoryFilter !== null ||
    brandFilter !== null ||
    priceBucketFilter !== null ||
    minRating !== null ||
    inStockOnly;

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2400);
  }, []);

  const refreshUsers = useCallback(async () => {
    const list = await api.listUsers();
    setUsers(list);
  }, []);

  const fetchHome = useCallback(async () => {
    setLoadingHome(true);
    try {
      const res = await api.recommendHome(activeUserId, diversityLambda);
      setHomeRecs(res);
    } finally {
      setLoadingHome(false);
    }
  }, [activeUserId, diversityLambda]);

  const fetchSearch = useCallback(async () => {
    setLoadingSearch(true);
    let min_price: number | null = null;
    let max_price: number | null = null;
    if (priceBucketFilter === "Under $75") max_price = 74.99;
    else if (priceBucketFilter === "$75 – $150") {
      min_price = 75;
      max_price = 150;
    } else if (priceBucketFilter === "$150 – $300") {
      min_price = 150;
      max_price = 300;
    } else if (priceBucketFilter === "$300+") min_price = 300;

    try {
      const res = await api.search({
        q: activeQuery,
        user_id: activeUserId,
        mode,
        alpha_bm25: Number((1 - alphaSemantic).toFixed(2)),
        alpha_semantic: alphaSemantic,
        personalization_weight: personalizationWeight,
        category: categoryFilter,
        brand: brandFilter,
        min_price,
        max_price,
        min_rating: minRating,
        in_stock_only: inStockOnly,
        sort_by: sortBy,
        limit: 24,
      });
      setSearchResp(res);
    } finally {
      setLoadingSearch(false);
    }
  }, [
    activeQuery,
    activeUserId,
    mode,
    alphaSemantic,
    personalizationWeight,
    categoryFilter,
    brandFilter,
    priceBucketFilter,
    minRating,
    inStockOnly,
    sortBy,
  ]);

  useEffect(() => {
    refreshUsers();
  }, [refreshUsers]);

  useEffect(() => {
    fetchHome();
  }, [fetchHome]);

  useEffect(() => {
    if (isSearchView) {
      fetchSearch();
    }
  }, [isSearchView, fetchSearch]);

  // Debounced typeahead
  useEffect(() => {
    if (!showSuggest) return;
    const handle = setTimeout(() => {
      api.suggest(queryInput).then(setSuggestions).catch(() => {});
    }, 120);
    return () => clearTimeout(handle);
  }, [queryInput, showSuggest]);

  // Outside click closes typeahead
  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (searchBoxRef.current && !searchBoxRef.current.contains(e.target as Node)) {
        setShowSuggest(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const handleLogEvent = useCallback(
    async (itemId: string, eventType: EventType) => {
      await api.logEvent(
        activeUserId,
        itemId,
        eventType,
        activeQuery.trim() || undefined
      );
      if (eventType === "cart") setSessionCartCount((c) => c + 1);
      if (eventType === "purchase") showToast("Purchase recorded — taste profile & CF factors updated");
      else if (eventType === "cart") showToast("Added to cart — session profile adapted");
      await Promise.all([refreshUsers(), fetchHome()]);
      if (isSearchView) fetchSearch();
    },
    [activeUserId, activeQuery, refreshUsers, fetchHome, isSearchView, fetchSearch, showToast]
  );

  const handleInspect = useCallback(
    async (itemId: string) => {
      setInspectItemId(itemId);
      const evType: EventType = activeQuery.trim() ? "search_click" : "view";
      await api.logEvent(activeUserId, itemId, evType, activeQuery.trim() || undefined);
      await Promise.all([refreshUsers(), fetchHome()]);
    },
    [activeUserId, activeQuery, refreshUsers, fetchHome]
  );

  const handleResetColdStart = async () => {
    await api.resetUser(activeUserId);
    showToast("Cleared user interaction history (Cold-Start state restored)");
    await Promise.all([refreshUsers(), fetchHome()]);
    if (isSearchView) fetchSearch();
  };

  const submitSearch = (qText: string) => {
    setQueryInput(qText);
    setActiveQuery(qText);
    setShowSuggest(false);
    setTab("discover");
  };

  const clearAllFilters = () => {
    setQueryInput("");
    setActiveQuery("");
    setCategoryFilter(null);
    setBrandFilter(null);
    setPriceBucketFilter(null);
    setMinRating(null);
    setInStockOnly(false);
    setSortBy("relevance");
  };

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Studio Header */}
      <header className="sticky top-0 z-30 bg-[#FDFCF9]/92 backdrop-blur-md border-b border-[#E2DDD5]">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <button
              type="button"
              onClick={() => {
                setTab("discover");
                clearAllFilters();
              }}
              className="flex items-baseline gap-2.5 cursor-pointer group"
            >
              <span className="font-serif-display text-2xl sm:text-3xl tracking-tight text-[#141413]">
                Atelier
              </span>
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.22em] text-[#D94E28] font-semibold">
                // Discovery
              </span>
            </button>

            <nav className="hidden md:flex items-center gap-1 bg-[#EFEAE1]/70 p-1 rounded-xl border border-[#E2DDD5]">
              <button
                type="button"
                onClick={() => setTab("discover")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                  tab === "discover"
                    ? "bg-[#FDFCF9] text-[#141413] shadow-xs"
                    : "text-[#5C5852] hover:text-[#141413]"
                }`}
              >
                <Compass className="w-3.5 h-3.5" />
                Storefront &amp; Search
              </button>
              <button
                type="button"
                onClick={() => setTab("eval")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                  tab === "eval"
                    ? "bg-[#FDFCF9] text-[#141413] shadow-xs"
                    : "text-[#5C5852] hover:text-[#141413]"
                }`}
              >
                <FlaskConical className="w-3.5 h-3.5" />
                Evaluation Lab
              </button>
            </nav>
          </div>

          {/* Right Controls: Persona Switcher + Cart */}
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 bg-[#F7F5F0] border border-[#E2DDD5] rounded-xl px-3 py-1.5">
              <User className="w-3.5 h-3.5 text-[#D94E28] shrink-0" />
              <select
                aria-label="Active User Persona"
                value={activeUserId}
                onChange={(e) => {
                  setActiveUserId(e.target.value);
                  setSessionCartCount(0);
                }}
                className="bg-transparent text-xs font-medium text-[#141413] focus:outline-none cursor-pointer max-w-[175px] sm:max-w-[230px]"
              >
                {users.map((u) => (
                  <option key={u.user_id} value={u.user_id}>
                    {u.name} ({u.interaction_count} events)
                  </option>
                ))}
              </select>
            </div>

            {activeUserId === "user_cold_start" && (activeUser?.interaction_count ?? 0) > 0 && (
              <button
                type="button"
                onClick={handleResetColdStart}
                title="Reset Cold-Start Visitor history"
                className="p-2 rounded-xl border border-[#E2DDD5] text-[#5C5852] hover:text-[#D94E28] hover:border-[#D94E28] cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            )}

            <div className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#141413] text-[#FDFCF9] text-xs font-mono-tech">
              <ShoppingBag className="w-3.5 h-3.5 text-[#D94E28]" />
              <span>{sessionCartCount}</span>
            </div>
          </div>
        </div>

        {/* Mobile Nav Row */}
        <div className="flex md:hidden border-t border-[#E2DDD5] px-4 py-2 gap-2">
          <button
            type="button"
            onClick={() => setTab("discover")}
            className={`flex-1 py-1.5 rounded-lg text-xs font-medium ${
              tab === "discover" ? "bg-[#141413] text-[#FDFCF9]" : "bg-[#EFEAE1] text-[#5C5852]"
            }`}
          >
            Storefront &amp; Search
          </button>
          <button
            type="button"
            onClick={() => setTab("eval")}
            className={`flex-1 py-1.5 rounded-lg text-xs font-medium ${
              tab === "eval" ? "bg-[#141413] text-[#FDFCF9]" : "bg-[#EFEAE1] text-[#5C5852]"
            }`}
          >
            Evaluation Lab
          </button>
        </div>
      </header>

      {/* Main Container */}
      <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 sm:px-8 py-6 sm:py-8">
        {tab === "eval" ? (
          <EvaluationLab />
        ) : (
          <div className="space-y-8">
            {/* Search Command Hero */}
            <section className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-2xl p-5 sm:p-7 shadow-[0_14px_40px_-28px_rgba(20,20,19,0.28)]">
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 mb-4">
                <div>
                  <div className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8C857B]">
                    Hybrid Retrieval · Reciprocal Rank Fusion · SVD + MMR
                  </div>
                  <h1 className="font-serif-display text-3xl sm:text-4xl text-[#141413] mt-0.5">
                    Search objects by intent, material, or specification.
                  </h1>
                </div>

                {/* Retrieval Mode Switcher */}
                <div className="flex items-center gap-1.5 bg-[#F7F5F0] p-1 rounded-xl border border-[#E2DDD5] self-start">
                  {(
                    [
                      { id: "hybrid", label: "Hybrid RRF" },
                      { id: "bm25", label: "Lexical BM25+" },
                      { id: "semantic", label: "Dense Semantic" },
                    ] as const
                  ).map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setMode(m.id)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-mono-tech transition-all cursor-pointer ${
                        mode === m.id
                          ? "bg-[#141413] text-[#FDFCF9]"
                          : "text-[#5C5852] hover:text-[#141413]"
                      }`}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Search Input + Autocomplete */}
              <div ref={searchBoxRef} className="relative">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    submitSearch(queryInput);
                  }}
                  className="flex items-center gap-2 bg-[#F7F5F0] border border-[#D4CEC2] focus-within:border-[#141413] rounded-xl p-1.5 transition-colors"
                >
                  <Search className="w-5 h-5 text-[#5C5852] ml-3 shrink-0" />
                  <input
                    type="text"
                    value={queryInput}
                    onFocus={() => setShowSuggest(true)}
                    onChange={(e) => {
                      setQueryInput(e.target.value);
                      setShowSuggest(true);
                    }}
                    placeholder="Try 'quiet headphones for airplane travel', 'warm ambient bedside glow', or 'headphnes'..."
                    className="flex-1 bg-transparent py-2 px-1 text-sm sm:text-base text-[#141413] placeholder:text-[#8C857B] focus:outline-none"
                  />
                  {queryInput && (
                    <button
                      type="button"
                      onClick={clearAllFilters}
                      className="p-2 text-[#8C857B] hover:text-[#141413] cursor-pointer"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => setShowTuning((v) => !v)}
                    className={`flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-mono-tech border transition-colors cursor-pointer ${
                      showTuning
                        ? "bg-[#EFEAE1] border-[#141413]/40 text-[#141413]"
                        : "border-transparent text-[#5C5852] hover:bg-[#EFEAE1]"
                    }`}
                  >
                    <Sliders className="w-3.5 h-3.5" />
                    <span className="hidden sm:inline">Weights</span>
                  </button>
                  <button
                    type="submit"
                    className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#D94E28] text-[#FDFCF9] text-xs sm:text-sm font-medium hover:bg-[#b93f1e] transition-colors cursor-pointer"
                  >
                    Search
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </form>

                {/* Typeahead Dropdown */}
                {showSuggest && suggestions && (
                  <div className="absolute left-0 right-0 top-full mt-2 z-40 bg-[#FDFCF9] border border-[#E2DDD5] rounded-xl shadow-xl p-4 grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <div className="font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B] mb-2">
                        Query Completions
                      </div>
                      <div className="space-y-1">
                        {suggestions.completions.map((comp) => (
                          <button
                            key={comp}
                            type="button"
                            onClick={() => submitSearch(comp)}
                            className="w-full text-left px-3 py-1.5 rounded-lg text-sm text-[#141413] hover:bg-[#EFEAE1] flex items-center justify-between cursor-pointer"
                          >
                            <span>{comp}</span>
                            <ArrowRight className="w-3 h-3 text-[#8C857B]" />
                          </button>
                        ))}
                      </div>
                    </div>
                    <div>
                      <div className="font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B] mb-2">
                        Instant Object Matches
                      </div>
                      <div className="space-y-1.5">
                        {suggestions.top_items.slice(0, 4).map((item) => (
                          <button
                            key={item.item_id}
                            type="button"
                            onClick={() => {
                              setShowSuggest(false);
                              handleInspect(item.item_id);
                            }}
                            className="w-full text-left px-3 py-1.5 rounded-lg hover:bg-[#EFEAE1] flex items-center justify-between gap-2 cursor-pointer"
                          >
                            <span className="text-xs font-medium text-[#141413] truncate">
                              {item.title}
                            </span>
                            <span className="font-mono-tech text-xs text-[#5C5852] shrink-0">
                              ${item.price.toFixed(0)}
                            </span>
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Example Intent Chips */}
              <div className="flex flex-wrap items-center gap-2 mt-3.5">
                <span className="font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B]">
                  Try:
                </span>
                {EXAMPLE_QUERIES.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => submitSearch(q)}
                    className="text-[11px] font-mono-tech px-2.5 py-1 rounded-full bg-[#F7F5F0] border border-[#E2DDD5] text-[#5C5852] hover:border-[#141413] hover:text-[#141413] transition-colors cursor-pointer"
                  >
                    {q}
                  </button>
                ))}
              </div>

              {/* Live Engine Parameter Sliders */}
              {showTuning && (
                <div className="mt-5 pt-4 border-t border-[#E2DDD5] grid grid-cols-1 md:grid-cols-3 gap-5">
                  <div>
                    <div className="flex justify-between text-xs font-mono-tech mb-1.5">
                      <span className="text-[#5C5852]">Lexical / Semantic Split</span>
                      <span className="text-[#141413] font-semibold">
                        {(1 - alphaSemantic).toFixed(2)} BM25 · {alphaSemantic.toFixed(2)} Sem
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={alphaSemantic}
                      onChange={(e) => setAlphaSemantic(parseFloat(e.target.value))}
                      className="w-full accent-[#D94E28]"
                    />
                  </div>
                  <div>
                    <div className="flex justify-between text-xs font-mono-tech mb-1.5">
                      <span className="text-[#5C5852]">Search Personalization Weight</span>
                      <span className="text-[#141413] font-semibold">
                        {(personalizationWeight * 100).toFixed(0)}%
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={0.5}
                      step={0.02}
                      value={personalizationWeight}
                      onChange={(e) => setPersonalizationWeight(parseFloat(e.target.value))}
                      className="w-full accent-[#234E44]"
                    />
                  </div>
                  <div>
                    <div className="flex justify-between text-xs font-mono-tech mb-1.5">
                      <span className="text-[#5C5852]">MMR Diversity λ (1=Pure Rel)</span>
                      <span className="text-[#141413] font-semibold">{diversityLambda.toFixed(2)}</span>
                    </div>
                    <input
                      type="range"
                      min={0.4}
                      max={1}
                      step={0.04}
                      value={diversityLambda}
                      onChange={(e) => setDiversityLambda(parseFloat(e.target.value))}
                      className="w-full accent-[#C97A16]"
                    />
                  </div>
                </div>
              )}
            </section>

            {/* VIEW A: SEARCH RESULTS + FACETS */}
            {isSearchView ? (
              <div className="grid grid-cols-1 lg:grid-cols-[260px_1fr] gap-6 items-start">
                {/* Faceted Sidebar */}
                <aside className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-2xl p-4 space-y-5 lg:sticky lg:top-20">
                  <div className="flex items-center justify-between border-b border-[#E2DDD5] pb-3">
                    <span className="font-mono-tech text-[11px] uppercase tracking-widest text-[#141413] font-semibold">
                      Facets &amp; Filters
                    </span>
                    <button
                      type="button"
                      onClick={clearAllFilters}
                      className="text-[11px] font-mono-tech text-[#D94E28] hover:underline cursor-pointer"
                    >
                      Reset all
                    </button>
                  </div>

                  {/* Categories */}
                  {searchResp && searchResp.facets.categories.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B]">
                        Category
                      </div>
                      {searchResp.facets.categories.map((b) => {
                        const active = categoryFilter === b.value;
                        return (
                          <button
                            key={b.value}
                            type="button"
                            onClick={() => setCategoryFilter(active ? null : b.value)}
                            className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs transition-colors cursor-pointer ${
                              active
                                ? "bg-[#141413] text-[#FDFCF9]"
                                : "text-[#5C5852] hover:bg-[#EFEAE1] hover:text-[#141413]"
                            }`}
                          >
                            <span className="truncate">{b.value}</span>
                            <span className="font-mono-tech text-[11px] opacity-75">{b.count}</span>
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {/* Brands */}
                  {searchResp && searchResp.facets.brands.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B]">
                        Brand
                      </div>
                      {searchResp.facets.brands.map((b) => {
                        const active = brandFilter === b.value;
                        return (
                          <button
                            key={b.value}
                            type="button"
                            onClick={() => setBrandFilter(active ? null : b.value)}
                            className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs transition-colors cursor-pointer ${
                              active
                                ? "bg-[#141413] text-[#FDFCF9]"
                                : "text-[#5C5852] hover:bg-[#EFEAE1] hover:text-[#141413]"
                            }`}
                          >
                            <span className="truncate">{b.value}</span>
                            <span className="font-mono-tech text-[11px] opacity-75">{b.count}</span>
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {/* Price Ranges */}
                  {searchResp && searchResp.facets.price_ranges.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B]">
                        Price Tier
                      </div>
                      {searchResp.facets.price_ranges.map((b) => {
                        const active = priceBucketFilter === b.value;
                        return (
                          <button
                            key={b.value}
                            type="button"
                            onClick={() => setPriceBucketFilter(active ? null : b.value)}
                            className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs transition-colors cursor-pointer ${
                              active
                                ? "bg-[#141413] text-[#FDFCF9]"
                                : "text-[#5C5852] hover:bg-[#EFEAE1] hover:text-[#141413]"
                            }`}
                          >
                            <span>{b.value}</span>
                            <span className="font-mono-tech text-[11px] opacity-75">{b.count}</span>
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {/* Rating & Stock */}
                  <div className="space-y-2 pt-2 border-t border-[#E2DDD5]">
                    <div className="font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B]">
                      Quality &amp; Stock
                    </div>
                    <div className="flex gap-2">
                      {[4.5, 4.0].map((r) => (
                        <button
                          key={r}
                          type="button"
                          onClick={() => setMinRating(minRating === r ? null : r)}
                          className={`flex-1 py-1.5 rounded-lg text-xs font-mono-tech border cursor-pointer ${
                            minRating === r
                              ? "bg-[#141413] text-[#FDFCF9] border-[#141413]"
                              : "bg-[#F7F5F0] text-[#5C5852] border-[#E2DDD5]"
                          }`}
                        >
                          {r}+ ★
                        </button>
                      ))}
                    </div>
                    <label className="flex items-center gap-2 text-xs text-[#5C5852] cursor-pointer pt-1">
                      <input
                        type="checkbox"
                        checked={inStockOnly}
                        onChange={(e) => setInStockOnly(e.target.checked)}
                        className="accent-[#141413]"
                      />
                      In-stock items only
                    </label>
                  </div>
                </aside>

                {/* Results Column */}
                <div className="space-y-4">
                  {/* Telemetry & Sort Bar */}
                  <div className="flex flex-wrap items-center justify-between gap-3 bg-[#FDFCF9] border border-[#E2DDD5] rounded-xl px-4 py-3">
                    <div className="flex flex-wrap items-center gap-2.5 text-xs">
                      <span className="font-semibold text-[#141413]">
                        {searchResp ? `${searchResp.total_hits} objects` : "Searching..."}
                      </span>
                      {searchResp && (
                        <span className="font-mono-tech text-[11px] px-2 py-0.5 rounded bg-[#EFEAE1] text-[#5C5852]">
                          {searchResp.latency_ms} ms (BM25 {searchResp.stage_timings_ms.bm25_ms} · Sem{" "}
                          {searchResp.stage_timings_ms.semantic_ms} · Rerank{" "}
                          {searchResp.stage_timings_ms.rerank_ms})
                        </span>
                      )}
                      {searchResp?.corrected_from && (
                        <span className="font-mono-tech text-[11px] px-2.5 py-0.5 rounded bg-[#D94E28]/10 text-[#D94E28]">
                          Auto-corrected "{searchResp.corrected_from}" → "{searchResp.effective_query}"
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="font-mono-tech text-[10px] uppercase tracking-wider text-[#8C857B]">
                        Sort
                      </span>
                      <select
                        value={sortBy}
                        onChange={(e) => setSortBy(e.target.value as SortBy)}
                        className="bg-[#F7F5F0] border border-[#E2DDD5] rounded-lg px-2.5 py-1 text-xs font-medium text-[#141413] cursor-pointer"
                      >
                        <option value="relevance">Hybrid Relevance</option>
                        <option value="popularity">Most Purchased</option>
                        <option value="rating">Highest Rated</option>
                        <option value="price_asc">Price: Low to High</option>
                        <option value="price_desc">Price: High to Low</option>
                      </select>
                    </div>
                  </div>

                  {loadingSearch && !searchResp ? (
                    <div className="p-12 text-center font-mono-tech text-xs text-[#5C5852]">
                      Executing retrieval pipeline...
                    </div>
                  ) : searchResp && searchResp.results.length === 0 ? (
                    <div className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-2xl p-12 text-center space-y-3">
                      <p className="font-serif-display text-2xl text-[#141413]">
                        No catalog objects matched those constraints.
                      </p>
                      <button
                        type="button"
                        onClick={clearAllFilters}
                        className="px-4 py-2 rounded-xl bg-[#141413] text-[#FDFCF9] text-xs font-medium cursor-pointer"
                      >
                        Clear Search &amp; Filters
                      </button>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-5">
                      {searchResp?.results.map((r) => (
                        <ProductCard
                          key={r.product.item_id}
                          ranked={r}
                          onInspect={handleInspect}
                          onEvent={handleLogEvent}
                        />
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ) : (
              /* VIEW B: PERSONALIZED DISCOVERY SHELVES */
              <div className="space-y-9">
                {/* Active Persona Telemetry Strip */}
                {activeUser && (
                  <section className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-2xl p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono-tech text-[10px] uppercase tracking-widest px-2 py-0.5 rounded bg-[#234E44] text-[#FDFCF9]">
                          Active Profile
                        </span>
                        <span className="font-semibold text-sm text-[#141413]">
                          {activeUser.name}
                        </span>
                        <span className="text-xs text-[#5C5852]">· {activeUser.persona}</span>
                        {homeRecs?.is_cold_start && (
                          <span className="font-mono-tech text-[10px] uppercase tracking-wider px-2 py-0.5 rounded bg-[#D94E28]/12 text-[#D94E28]">
                            Cold-Start Mode
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-[#5C5852] max-w-2xl">{activeUser.description}</p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {homeRecs?.inferred_taste_tags.map((tag) => (
                        <span
                          key={tag}
                          className="font-mono-tech text-[10px] uppercase tracking-wider px-2.5 py-1 rounded-full bg-[#EFEAE1] text-[#141413]"
                        >
                          #{tag}
                        </span>
                      ))}
                      {homeRecs && (
                        <span className="font-mono-tech text-[11px] text-[#8C857B] ml-1 flex items-center gap-1">
                          <Activity className="w-3 h-3" /> {homeRecs.latency_ms} ms
                        </span>
                      )}
                    </div>
                  </section>
                )}

                {/* Quick Category Explore Bar */}
                <div className="flex flex-wrap gap-2">
                  {[
                    "Audio & Acoustics",
                    "Desk & Workspace",
                    "Lighting & Atmosphere",
                    "Carry & Travel",
                    "Home Objects",
                    "Wearables & Time",
                  ].map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setCategoryFilter(cat)}
                      className="px-3.5 py-2 rounded-xl bg-[#FDFCF9] border border-[#E2DDD5] text-xs font-medium text-[#141413] hover:border-[#D94E28] hover:text-[#D94E28] transition-colors cursor-pointer"
                    >
                      {cat}
                    </button>
                  ))}
                </div>

                {/* Recommendation Shelves */}
                {loadingHome && !homeRecs ? (
                  <div className="p-12 text-center font-mono-tech text-xs text-[#5C5852]">
                    Generating personalized SVD + Content + MMR shelves...
                  </div>
                ) : (
                  homeRecs?.shelves.map((shelf) => (
                    <section key={shelf.shelf_id} className="space-y-4">
                      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2 border-b border-[#E2DDD5] pb-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <Sparkles className="w-4 h-4 text-[#D94E28]" />
                            <h2 className="font-serif-display text-2xl sm:text-3xl text-[#141413]">
                              {shelf.title}
                            </h2>
                          </div>
                          <p className="text-xs text-[#5C5852] mt-0.5">{shelf.subtitle}</p>
                        </div>
                        <span className="font-mono-tech text-[10px] uppercase tracking-widest px-2.5 py-1 rounded bg-[#EFEAE1] text-[#5C5852] self-start">
                          strategy: {shelf.strategy}
                        </span>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
                        {shelf.items.map((r) => (
                          <ProductCard
                            key={`${shelf.shelf_id}-${r.product.item_id}`}
                            ranked={r}
                            onInspect={handleInspect}
                            onEvent={handleLogEvent}
                          />
                        ))}
                      </div>
                    </section>
                  ))
                )}
              </div>
            )}
          </div>
        )}
      </main>

      {/* Product Detail & Item-to-Item Drawer */}
      <ProductDrawer
        itemId={inspectItemId}
        onClose={() => setInspectItemId(null)}
        onInspectItem={handleInspect}
        onEvent={handleLogEvent}
      />

      {/* Toast */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-xl bg-[#141413] text-[#FDFCF9] text-xs font-mono-tech shadow-xl border border-[#FDFCF9]/10 animate-reveal">
          {toast}
        </div>
      )}
    </div>
  );
}

export default App;
