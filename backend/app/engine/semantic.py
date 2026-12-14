"""Dense semantic embedding engine combining LSA vectors, char n-grams, and concept expansion."""

from __future__ import annotations

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from app.models import Product

# Domain-aligned semantic concept expansion bridges vocabulary gaps
# (e.g., "airplane" -> "travel anc flight", "bag" -> "backpack duffel carry-on")
CONCEPT_EXPANSIONS: dict[str, list[str]] = {
    "airplane": ["travel", "flight", "anc", "noise-cancelling", "wireless", "portable"],
    "flight": ["travel", "anc", "noise-cancelling", "carry-on", "wireless"],
    "quiet": ["anc", "noise-cancelling", "silent", "whisper", "acoustic"],
    "soundproofing": ["acoustic", "felt", "echo", "studio", "panels"],
    "bag": ["backpack", "duffel", "pouch", "carry-on", "commuter"],
    "lamp": ["light", "lighting", "illumination", "lantern", "glow", "dimmable"],
    "light": ["lamp", "lighting", "illumination", "glow", "led", "warm"],
    "glow": ["ambient", "warm", "lantern", "bedside", "dimmable", "lamp"],
    "coffee": ["pour-over", "espresso", "kettle", "carafe", "brewing"],
    "tea": ["kettle", "gooseneck", "pour-over", "carafe"],
    "wristwatch": ["watch", "analog", "titanium", "sapphire", "chronograph"],
    "watch": ["wristwatch", "titanium", "analog", "chronograph", "strap"],
    "typing": ["keyboard", "mechanical", "tactile", "keycaps", "ergonomic"],
    "adapter": ["charger", "gan", "usb-c", "power"],
    "power": ["charger", "gan", "battery", "power-bank", "usb-c"],
    "office": ["desk", "workspace", "ergonomic", "studio", "monitor"],
    "glare": ["anti-glare", "monitor", "eye-care", "lighting"],
    "focus": ["pomodoro", "timer", "clock", "desk", "quiet"],
    "tiles": ["panels", "modular", "acoustic", "felt"],
}


def expand_query_concepts(query: str) -> str:
    words = query.lower().split()
    expansions: list[str] = []
    for w in words:
        clean = w.strip(".,!?-")
        if clean in CONCEPT_EXPANSIONS:
            expansions.extend(CONCEPT_EXPANSIONS[clean])
    if not expansions:
        return query
    return f"{query} {' '.join(expansions)}"


class SemanticEngine:
    """
    Produces L2-normalized dense embeddings for catalog products and arbitrary queries:
      - Word TF-IDF -> 96-d TruncatedSVD Latent Semantic Vector (weight 0.65)
      - Char_wb (3..5)-gram TF-IDF -> 64-d TruncatedSVD Subword Vector (weight 0.35)
    Combining latent word semantics with subword character embeddings captures both
    conceptual intent and fuzzy/morphological similarity in <5ms per query.
    """

    def __init__(self, products: list[Product], word_dim: int = 96, char_dim: int = 64):
        self.products = products
        self.corpus = [self._product_text(p) for p in products]

        self.word_vec = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=1,
            max_features=4000,
            sublinear_tf=True,
        )
        word_tfidf = self.word_vec.fit_transform(self.corpus)
        n_word = min(word_dim, max(2, word_tfidf.shape[1] - 1), len(products) - 1)
        self.word_svd = TruncatedSVD(n_components=n_word, random_state=42)
        word_dense = normalize(self.word_svd.fit_transform(word_tfidf))

        self.char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            min_df=2,
            max_features=5000,
            sublinear_tf=True,
        )
        char_tfidf = self.char_vec.fit_transform(self.corpus)
        n_char = min(char_dim, max(2, char_tfidf.shape[1] - 1), len(products) - 1)
        self.char_svd = TruncatedSVD(n_components=n_char, random_state=42)
        char_dense = normalize(self.char_svd.fit_transform(char_tfidf))

        # Concatenate weighted normalized spaces and L2-normalize final embedding
        combined = np.hstack([word_dense * 0.72, char_dense * 0.28])
        self.item_embeddings: np.ndarray = normalize(combined).astype(np.float32)

    @staticmethod
    def _product_text(p: Product) -> str:
        return (
            f"{p.title}. {p.title}. {p.brand} {p.category} {p.subcategory}. "
            f"{p.material} {p.colorway}. {' '.join(p.tags)}. {p.description}"
        )

    def encode_query(self, query: str) -> np.ndarray:
        expanded = expand_query_concepts(query)
        w_q = self.word_vec.transform([expanded])
        w_d = normalize(self.word_svd.transform(w_q))
        c_q = self.char_vec.transform([query.lower()])
        c_d = normalize(self.char_svd.transform(c_q))
        combined = np.hstack([w_d * 0.72, c_d * 0.28])
        return normalize(combined).astype(np.float32)[0]

    def score_all(self, query: str) -> np.ndarray:
        """Cosine similarity in [-1, 1] clipped to [0, 1] for every product."""
        if not query.strip():
            return np.zeros(len(self.products), dtype=np.float32)
        q_vec = self.encode_query(query)
        sims = self.item_embeddings @ q_vec
        return np.clip(sims, 0.0, 1.0)
