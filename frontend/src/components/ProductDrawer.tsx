import React, { useEffect, useState } from "react";
import { Check, Loader2, PackageCheck, ShoppingBag, Sparkles, Star, X, Zap } from "lucide-react";
import { api } from "../api";
import type { EventType, Product, RankedProduct, SimilarItemsResponse } from "../types";
import { ProductGlyph } from "./ProductGlyph";

interface ProductDrawerProps {
  itemId: string | null;
  onClose: () => void;
  onInspectItem: (itemId: string) => void;
  onEvent: (itemId: string, eventType: EventType) => void;
}

const MiniRecRow: React.FC<{
  ranked: RankedProduct;
  onClick: () => void;
  onQuickCart: () => void;
}> = ({ ranked, onClick, onQuickCart }) => {
  const { product, scores } = ranked;
  return (
    <div
      onClick={onClick}
      className="flex items-center gap-3 p-2.5 rounded-xl border border-[#E2DDD5] bg-[#FDFCF9] hover:border-[#141413]/40 cursor-pointer transition-all group"
    >
      <div className="w-14 h-14 rounded-lg bg-[#F3EFE7] border border-[#E2DDD5] flex items-center justify-center shrink-0">
        <ProductGlyph
          motif={product.visual_motif}
          accentHex={product.accent_hex}
          colorway={product.colorway}
          size="sm"
        />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5 text-[10px] font-mono-tech uppercase tracking-wider text-[#8C857B]">
          <span>{product.brand}</span>
          <span>·</span>
          <span>{product.subcategory}</span>
        </div>
        <div className="text-[13px] font-semibold text-[#141413] truncate group-hover:text-[#D94E28]">
          {product.title}
        </div>
        <div className="flex items-center gap-2 mt-0.5 text-[11px] text-[#5C5852]">
          <span className="font-mono-tech font-medium text-[#141413]">${product.price.toFixed(0)}</span>
          <span className="font-mono-tech text-[10px] text-[#234E44]">
            sim {(scores.final_score * 100).toFixed(0)}%
          </span>
        </div>
      </div>
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          onQuickCart();
        }}
        className="px-2.5 py-1.5 rounded-lg border border-[#E2DDD5] text-[11px] font-medium text-[#141413] hover:bg-[#141413] hover:text-[#FDFCF9] transition-colors cursor-pointer shrink-0"
      >
        + Cart
      </button>
    </div>
  );
};

export const ProductDrawer: React.FC<ProductDrawerProps> = ({
  itemId,
  onClose,
  onInspectItem,
  onEvent,
}) => {
  const [data, setData] = useState<SimilarItemsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [actionDone, setActionDone] = useState<string | null>(null);

  useEffect(() => {
    if (!itemId) {
      setData(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    api
      .recommendSimilar(itemId)
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [itemId]);

  if (!itemId) return null;

  const anchor: Product | undefined = data?.anchor_item;

  const triggerAction = (type: EventType, label: string) => {
    if (!anchor) return;
    onEvent(anchor.item_id, type);
    setActionDone(label);
    setTimeout(() => setActionDone(null), 1500);
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#141413]/35 backdrop-blur-[2px]" onClick={onClose}>
      <aside
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-xl h-full bg-[#F7F5F0] border-l border-[#E2DDD5] shadow-2xl overflow-y-auto flex flex-col"
      >
        <div className="sticky top-0 z-10 flex items-center justify-between px-6 py-4 bg-[#FDFCF9]/95 backdrop-blur border-b border-[#E2DDD5]">
          <div className="flex items-center gap-2">
            <span className="font-mono-tech text-[11px] uppercase tracking-widest text-[#8C857B]">
              Object Dossier
            </span>
            {data && (
              <span className="font-mono-tech text-[11px] px-2 py-0.5 rounded bg-[#EFEAE1] text-[#5C5852]">
                {data.latency_ms} ms
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg border border-[#E2DDD5] text-[#5C5852] hover:text-[#141413] hover:bg-[#EFEAE1] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {loading && !anchor ? (
          <div className="flex-1 flex items-center justify-center p-12 text-[#5C5852] gap-2">
            <Loader2 className="w-5 h-5 animate-spin" />
            <span className="font-mono-tech text-xs">Retrieving item-to-item neighborhood...</span>
          </div>
        ) : anchor ? (
          <div className="p-6 space-y-7">
            {/* Hero Product Card */}
            <div className="bg-[#FDFCF9] border border-[#E2DDD5] rounded-2xl overflow-hidden">
              <div className="h-56 bg-[#F3EFE7] border-b border-[#E2DDD5] flex items-center justify-center relative">
                <ProductGlyph
                  motif={anchor.visual_motif}
                  accentHex={anchor.accent_hex}
                  colorway={anchor.colorway}
                  size="lg"
                />
                <span className="absolute bottom-3 left-4 font-mono-tech text-[11px] uppercase tracking-widest text-[#5C5852]">
                  {anchor.material} · {anchor.colorway}
                </span>
              </div>

              <div className="p-5 space-y-4">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="font-mono-tech text-[11px] uppercase tracking-wider text-[#D94E28]">
                      {anchor.brand} · {anchor.category}
                    </div>
                    <h2 className="font-serif-display text-3xl text-[#141413] leading-tight mt-0.5">
                      {anchor.title}
                    </h2>
                  </div>
                  <div className="text-right shrink-0">
                    <div className="font-mono-tech text-2xl font-semibold text-[#141413]">
                      ${anchor.price.toFixed(0)}
                    </div>
                    <div className="flex items-center justify-end gap-1 text-xs text-[#5C5852]">
                      <Star className="w-3.5 h-3.5 fill-[#C97A16] text-[#C97A16]" />
                      <span className="font-mono-tech font-medium">{anchor.rating.toFixed(2)}</span>
                      <span>({anchor.review_count})</span>
                    </div>
                  </div>
                </div>

                <p className="text-[13.5px] leading-relaxed text-[#5C5852]">{anchor.description}</p>

                <div className="flex flex-wrap gap-1.5">
                  {anchor.tags.map((tag) => (
                    <span
                      key={tag}
                      className="font-mono-tech text-[10px] uppercase tracking-wider px-2 py-0.5 rounded-md bg-[#EFEAE1] text-[#5C5852]"
                    >
                      #{tag}
                    </span>
                  ))}
                </div>

                <div className="grid grid-cols-2 gap-3 pt-2">
                  <button
                    type="button"
                    disabled={!anchor.in_stock}
                    onClick={() => triggerAction("cart", "Added to Cart")}
                    className="flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl border border-[#141413] bg-[#FDFCF9] text-[#141413] text-sm font-medium hover:bg-[#EFEAE1] transition-colors cursor-pointer disabled:opacity-40"
                  >
                    {actionDone === "Added to Cart" ? (
                      <>
                        <Check className="w-4 h-4 text-[#234E44]" /> Added
                      </>
                    ) : (
                      <>
                        <ShoppingBag className="w-4 h-4" /> Add to Cart
                      </>
                    )}
                  </button>
                  <button
                    type="button"
                    disabled={!anchor.in_stock}
                    onClick={() => triggerAction("purchase", "Purchased")}
                    className="flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-[#141413] text-[#FDFCF9] text-sm font-medium hover:bg-[#D94E28] transition-colors cursor-pointer disabled:opacity-40"
                  >
                    {actionDone === "Purchased" ? (
                      <>
                        <PackageCheck className="w-4 h-4" /> Purchased!
                      </>
                    ) : (
                      <>
                        <Zap className="w-4 h-4" /> Instant Purchase
                      </>
                    )}
                  </button>
                </div>
                <p className="text-[11px] font-mono-tech text-[#8C857B] text-center">
                  Interactions persist to SQLite and immediately update your live profile vector.
                </p>
              </div>
            </div>

            {/* Similar Items */}
            {data && data.similar_items.length > 0 && (
              <section className="space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-semibold text-[#141413] flex items-center gap-1.5">
                      <Sparkles className="w-4 h-4 text-[#234E44]" />
                      Similar Objects (Content + CF)
                    </h3>
                    <p className="text-[11px] text-[#5C5852]">
                      Cosine neighborhood over 160-d dense semantic vectors + user co-views
                    </p>
                  </div>
                </div>
                <div className="space-y-2">
                  {data.similar_items.map((r) => (
                    <MiniRecRow
                      key={r.product.item_id}
                      ranked={r}
                      onClick={() => onInspectItem(r.product.item_id)}
                      onQuickCart={() => onEvent(r.product.item_id, "cart")}
                    />
                  ))}
                </div>
              </section>
            )}

            {/* Frequently Paired */}
            {data && data.frequently_paired.length > 0 && (
              <section className="space-y-3 pb-6">
                <div>
                  <h3 className="text-sm font-semibold text-[#141413]">
                    Frequently Paired With
                  </h3>
                  <p className="text-[11px] text-[#5C5852]">
                    Cross-subcategory collaborative co-occurrence complements
                  </p>
                </div>
                <div className="space-y-2">
                  {data.frequently_paired.map((r) => (
                    <MiniRecRow
                      key={r.product.item_id}
                      ranked={r}
                      onClick={() => onInspectItem(r.product.item_id)}
                      onQuickCart={() => onEvent(r.product.item_id, "cart")}
                    />
                  ))}
                </div>
              </section>
            )}
          </div>
        ) : null}
      </aside>
    </div>
  );
};
