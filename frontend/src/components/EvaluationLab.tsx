import React, { useEffect, useState } from "react";
import { Activity, BarChart3, Cpu, Layers, RefreshCw } from "lucide-react";
import { api } from "../api";
import type { EvaluationResponse } from "../types";

const MetricCell: React.FC<{ value: number; highlight?: boolean }> = ({ value, highlight }) => (
  <div className="flex items-center gap-2">
    <div className="w-16 h-1.5 bg-[#EFEAE1] rounded-full overflow-hidden hidden sm:block">
      <div
        className="h-full rounded-full"
        style={{
          width: `${Math.min(100, Math.round(value * 100))}%`,
          backgroundColor: highlight ? "#D94E28" : "#234E44",
        }}
      />
    </div>
    <span className={`font-mono-tech text-[12px] ${highlight ? "font-semibold text-[#141413]" : "text-[#5C5852]"}`}>
      {value.toFixed(4)}
    </span>
  </div>
);

export const EvaluationLab: React.FC = () => {
  const [evalData, setEvalData] = useState<EvaluationResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const loadEval = (refresh = false) => {
    setLoading(true);
    api
      .evaluate(refresh)
      .then(setEvalData)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadEval(false);
  }, []);

  return (
    <div className="space-y-8 animate-reveal">
      {/* Header & Pipeline Architecture */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E2DDD5] pb-5">
        <div>
          <div className="font-mono-tech text-[11px] uppercase tracking-widest text-[#D94E28]">
            Offline Evaluation &amp; System Architecture
          </div>
          <h2 className="font-serif-display text-4xl text-[#141413] mt-1">
            Retrieval &amp; Ranking Benchmark Lab
          </h2>
          <p className="text-sm text-[#5C5852] mt-1 max-w-2xl">
            Live metrics computed against graded relevance qrels (Search IR) and chronological 80/20
            user holdout splits (Recommender Systems).
          </p>
        </div>

        <button
          type="button"
          onClick={() => loadEval(true)}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 rounded-xl border border-[#141413] bg-[#FDFCF9] text-xs font-mono-tech uppercase tracking-wider hover:bg-[#141413] hover:text-[#FDFCF9] transition-colors cursor-pointer disabled:opacity-50 self-start"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Recompute Suite
        </button>
      </div>

      {/* System Pipeline Architecture Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {[
          {
            icon: Cpu,
            step: "Stage 01 · Retrieval",
            title: "BM25+ & Dense LSA",
            desc: "Field-weighted inverted index (3x title, 2.2x brand) + 160-d L2-normalized word/char SVD embeddings with concept expansion.",
          },
          {
            icon: Layers,
            step: "Stage 02 · Fusion",
            title: "Reciprocal Rank Fusion",
            desc: "Parameter-robust rank fusion (k=35) combined with query-time Levenshtein typo correction & dynamic facet aggregation.",
          },
          {
            icon: Activity,
            step: "Stage 03 · Personalize",
            title: "SVD CF + Content Vector",
            desc: "Implicit User×Item TruncatedSVD fold-in + item-item cosine co-occurrence + exponentially decayed session profile.",
          },
          {
            icon: BarChart3,
            step: "Stage 04 · Diversity",
            title: "MMR Reranker",
            desc: "Maximal Marginal Relevance trades off relevance vs intra-list similarity (tunable λ) to avoid echo-chamber shelves.",
          },
        ].map((card) => (
          <div key={card.step} className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-xl p-4 space-y-2">
            <div className="flex items-center justify-between text-[#D94E28]">
              <span className="font-mono-tech text-[10px] uppercase tracking-widest">{card.step}</span>
              <card.icon className="w-4 h-4" />
            </div>
            <h3 className="text-sm font-semibold text-[#141413]">{card.title}</h3>
            <p className="text-[12px] text-[#5C5852] leading-relaxed">{card.desc}</p>
          </div>
        ))}
      </div>

      {loading && !evalData ? (
        <div className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-2xl p-12 text-center font-mono-tech text-xs text-[#5C5852]">
          Running offline evaluation suite across 240 items, 60 users, and 16 benchmark queries...
        </div>
      ) : evalData ? (
        <>
          {/* Dataset Summary Pills */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              { label: "Catalog Objects", val: evalData.num_catalog_items },
              { label: "User Personas", val: evalData.num_users },
              { label: "Logged Events", val: evalData.num_interactions.toLocaleString() },
              { label: "Graded Search Queries", val: evalData.num_search_queries },
            ].map((s) => (
              <div key={s.label} className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-xl px-4 py-3">
                <div className="font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B]">
                  {s.label}
                </div>
                <div className="font-mono-tech text-2xl font-semibold text-[#141413] mt-0.5">{s.val}</div>
              </div>
            ))}
          </div>

          {/* Search IR Table */}
          <section className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-2xl overflow-hidden">
            <div className="px-5 py-4 border-b border-[#E2DDD5] flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-[#141413]">
                  Search Information Retrieval Benchmarks
                </h3>
                <p className="text-xs text-[#5C5852]">
                  Evaluated on 16 curated multi-intent queries (exact matches, semantic synonym gaps, and typos)
                </p>
              </div>
              <span className="font-mono-tech text-[11px] px-2.5 py-1 rounded bg-[#234E44]/10 text-[#234E44]">
                Graded Qrels (0/1/2)
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#E2DDD5] bg-[#F7F5F0] text-[11px] font-mono-tech uppercase tracking-wider text-[#5C5852]">
                    <th className="py-3 px-5">Retrieval Model</th>
                    <th className="py-3 px-4">NDCG@5</th>
                    <th className="py-3 px-4">NDCG@10</th>
                    <th className="py-3 px-4">MRR@10</th>
                    <th className="py-3 px-4">Recall@10</th>
                    <th className="py-3 px-4">Precision@5</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2DDD5]/70 text-sm">
                  {evalData.search_benchmarks.map((row) => {
                    const isHybrid = row.model_name.includes("Hybrid");
                    return (
                      <tr key={row.model_name} className={isHybrid ? "bg-[#D94E28]/[0.03]" : ""}>
                        <td className="py-3.5 px-5 font-medium text-[#141413]">{row.model_name}</td>
                        <td className="py-3.5 px-4"><MetricCell value={row.ndcg_at_5} highlight={isHybrid} /></td>
                        <td className="py-3.5 px-4"><MetricCell value={row.ndcg_at_10} highlight={isHybrid} /></td>
                        <td className="py-3.5 px-4"><MetricCell value={row.mrr_at_10} highlight={isHybrid} /></td>
                        <td className="py-3.5 px-4"><MetricCell value={row.recall_at_10} highlight={isHybrid} /></td>
                        <td className="py-3.5 px-4"><MetricCell value={row.precision_at_5} highlight={isHybrid} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {/* Recommender Table */}
          <section className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-2xl overflow-hidden">
            <div className="px-5 py-4 border-b border-[#E2DDD5] flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-[#141413]">
                  Recommender System Temporal Holdout Benchmarks
                </h3>
                <p className="text-xs text-[#5C5852]">
                  Strict chronological 80/20 split: models trained on earliest 80% interactions, evaluated on unseen future items
                </p>
              </div>
              <span className="font-mono-tech text-[11px] px-2.5 py-1 rounded bg-[#D94E28]/10 text-[#D94E28]">
                Top-10 Unseen Holdout
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#E2DDD5] bg-[#F7F5F0] text-[11px] font-mono-tech uppercase tracking-wider text-[#5C5852]">
                    <th className="py-3 px-5">Recommender Strategy</th>
                    <th className="py-3 px-4">HitRate@10</th>
                    <th className="py-3 px-4">Recall@10</th>
                    <th className="py-3 px-4">NDCG@10</th>
                    <th className="py-3 px-4">Catalog Coverage</th>
                    <th className="py-3 px-4">Diversity (ILD)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2DDD5]/70 text-sm">
                  {evalData.recommender_benchmarks.map((row) => {
                    const isHybrid = row.model_name.includes("Hybrid");
                    return (
                      <tr key={row.model_name} className={isHybrid ? "bg-[#D94E28]/[0.03]" : ""}>
                        <td className="py-3.5 px-5 font-medium text-[#141413]">{row.model_name}</td>
                        <td className="py-3.5 px-4"><MetricCell value={row.hit_rate_at_10} highlight={isHybrid} /></td>
                        <td className="py-3.5 px-4"><MetricCell value={row.recall_at_10} highlight={isHybrid} /></td>
                        <td className="py-3.5 px-4"><MetricCell value={row.ndcg_at_10} highlight={isHybrid} /></td>
                        <td className="py-3.5 px-4"><MetricCell value={row.catalog_coverage} highlight={isHybrid} /></td>
                        <td className="py-3.5 px-4"><MetricCell value={row.intra_list_diversity} highlight={isHybrid} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
};
