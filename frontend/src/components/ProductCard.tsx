import React, { useState } from "react";
import { Check, Eye, Plus, ShoppingBag, SlidersHorizontal, Sparkles, Star } from "lucide-react";
import type { EventType, RankedProduct } from "../types";
import { ProductGlyph } from "./ProductGlyph";

interface ProductCardProps {
  ranked: RankedProduct;
  showTelemetry?: boolean;
  onInspect: (itemId: string) => void;
  onEvent: (itemId: string, eventType: EventType) => void;
}

const ScoreBar: React.FC<{ label: string; value: number; color: string }> = ({ label, value, color }) => (
  <div className="flex items-center gap-2 text-[11px] font-mono-tech">
    <span className="w-16 text-[#5C5852] uppercase tracking-wider">{label}</span>
    <div className="flex-1 h-1.5 bg-[#EFEAE1] rounded-full overflow-hidden">
      <div
        className="h-full rounded-full transition-all duration-500"
        style={{ width: `${Math.min(100, Math.round(value * 100))}%`, backgroundColor: color }}
      />
    </div>
    <span className="w-10 text-right text-[#141413] font-medium">{(value * 100).toFixed(0)}%</span>
  </div>
);

export const ProductCard: React.FC<ProductCardProps> = ({
  ranked,
  showTelemetry = true,
  onInspect,
  onEvent,
}) => {
  const { product, rank, scores } = ranked;
  const [expandScores, setExpandScores] = useState(false);
  const [justAdded, setJustAdded] = useState(false);

  const handleCart = (e: React.MouseEvent) => {
    e.stopPropagation();
    onEvent(product.item_id, "cart");
    setJustAdded(true);
    setTimeout(() => setJustAdded(false), 1200);
  };

  return (
    <article
      onClick={() => onInspect(product.item_id)}
      className="group relative flex flex-col justify-between bg-[#FDFCF9] border border-[#E2DDD5] rounded-xl overflow-hidden cursor-pointer transition-all duration-200 hover:border-[#141413]/40 hover:shadow-[0_12px_28px_-14px_rgba(20,20,19,0.22)] animate-reveal"
    >
      {/* Top Visual Stage */}
      <div className="relative h-44 bg-[#F3EFE7] border-b border-[#E2DDD5] flex items-center justify-center overflow-hidden">
        <div className="absolute top-2.5 left-2.5 flex items-center gap-1.5">
          <span className="font-mono-tech text-[11px] font-semibold px-2 py-0.5 rounded bg-[#141413] text-[#FDFCF9]">
            #{rank}
          </span>
          {!product.in_stock && (
            <span className="font-mono-tech text-[10px] uppercase tracking-wider px-2 py-0.5 rounded bg-[#E2DDD5] text-[#5C5852]">
              Restocking
            </span>
          )}
        </div>

        <div className="absolute top-2.5 right-2.5 flex items-center gap-1 bg-[#FDFCF9]/90 backdrop-blur-xs border border-[#E2DDD5] rounded-full px-2 py-0.5">
          <Star className="w-3 h-3 fill-[#C97A16] text-[#C97A16]" />
          <span className="font-mono-tech text-[11px] font-medium text-[#141413]">
            {product.rating.toFixed(1)}
          </span>
          <span className="font-mono-tech text-[10px] text-[#8C857B]">({product.review_count})</span>
        </div>

        <ProductGlyph
          motif={product.visual_motif}
          accentHex={product.accent_hex}
          colorway={product.colorway}
          size="md"
        />

        <span className="absolute bottom-2 left-3 font-mono-tech text-[10px] uppercase tracking-widest text-[#8C857B]">
          {product.colorway}
        </span>
      </div>

      {/* Body */}
      <div className="p-4 flex-1 flex flex-col justify-between gap-3">
        <div>
          <div className="flex items-center justify-between gap-2 text-[11px] font-mono-tech uppercase tracking-wider text-[#5C5852] mb-1">
            <span>{product.brand}</span>
            <span className="text-[#8C857B]">{product.subcategory}</span>
          </div>
          <h3 className="text-[15px] font-semibold leading-snug text-[#141413] group-hover:text-[#D94E28] transition-colors line-clamp-2">
            {product.title}
          </h3>
          <p className="mt-1.5 text-[12px] text-[#5C5852] line-clamp-2 leading-relaxed">
            {product.description}
          </p>
        </div>

        {/* Matched Terms / Explanation Pill */}
        {scores.explanation && (
          <div className="flex items-start gap-1.5 text-[11px] text-[#234E44] bg-[#234E44]/[0.06] border border-[#234E44]/15 rounded-lg px-2.5 py-1.5">
            <Sparkles className="w-3.5 h-3.5 shrink-0 mt-0.5 text-[#234E44]" />
            <span className="leading-snug line-clamp-2">{scores.explanation}</span>
          </div>
        )}

        {/* Expandable Ranking Telemetry */}
        {showTelemetry && (
          <div className="border-t border-[#E2DDD5]/80 pt-2.5">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setExpandScores((v) => !v);
              }}
              className="w-full flex items-center justify-between text-[11px] font-mono-tech text-[#5C5852] hover:text-[#141413] cursor-pointer"
            >
              <span className="flex items-center gap-1.5">
                <SlidersHorizontal className="w-3 h-3" />
                Score {(scores.final_score * 100).toFixed(1)}
              </span>
              <span className="underline decoration-dotted">
                {expandScores ? "Hide signals" : "Inspect rank"}
              </span>
            </button>

            {expandScores && (
              <div className="mt-2.5 space-y-1.5 pt-1" onClick={(e) => e.stopPropagation()}>
                {scores.bm25_score > 0 && (
                  <ScoreBar label="BM25 / CF" value={scores.bm25_score} color="#141413" />
                )}
                <ScoreBar label="Semantic" value={scores.semantic_score} color="#234E44" />
                {scores.personalization_score > 0 && (
                  <ScoreBar label="Personal" value={scores.personalization_score} color="#D94E28" />
                )}
                <ScoreBar label="Quality" value={scores.popularity_score} color="#C97A16" />
                {scores.matched_terms.length > 0 && (
                  <div className="flex flex-wrap gap-1 pt-1">
                    {scores.matched_terms.slice(0, 5).map((t) => (
                      <span
                        key={t}
                        className="font-mono-tech text-[10px] px-1.5 py-0.5 rounded bg-[#EFEAE1] text-[#141413]"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Footer Price & Actions */}
        <div className="flex items-center justify-between pt-2 border-t border-[#E2DDD5]">
          <div>
            <span className="font-mono-tech text-[16px] font-semibold text-[#141413]">
              ${product.price.toFixed(0)}
            </span>
            <span className="ml-1.5 font-mono-tech text-[10px] text-[#8C857B]">
              {product.sales_count} sold
            </span>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onInspect(product.item_id);
              }}
              title="Inspect & similar items"
              className="p-2 rounded-lg border border-[#E2DDD5] text-[#5C5852] hover:text-[#141413] hover:border-[#141413]/40 transition-colors cursor-pointer"
            >
              <Eye className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={handleCart}
              disabled={!product.in_stock}
              className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-[12px] font-medium transition-all cursor-pointer ${
                justAdded
                  ? "bg-[#234E44] text-[#FDFCF9]"
                  : product.in_stock
                  ? "bg-[#141413] text-[#FDFCF9] hover:bg-[#D94E28]"
                  : "bg-[#EFEAE1] text-[#8C857B] cursor-not-allowed"
              }`}
            >
              {justAdded ? (
                <>
                  <Check className="w-3.5 h-3.5" /> Added
                </>
              ) : (
                <>
                  <Plus className="w-3.5 h-3.5" />
                  <ShoppingBag className="w-3 h-3" />
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </article>
  );
};
