# ATELIER // Hybrid Search & Personalized Recommender System

An end-to-end **Hybrid Search + Two-Stage Recommender System** for e-commerce product discovery, built with a **Python / FastAPI / scikit-learn / SQLite** ML backend and a **React / TypeScript / Vite / Tailwind CSS** storefront & ranking inspector UI.

## System Architecture

1. **Catalog & Interaction Data (`backend/app/data/catalog_generator.py`)**
   - 240 curated design & tech products across 6 categories (`Audio & Acoustics`, `Desk & Workspace`, `Lighting & Atmosphere`, `Carry & Travel`, `Home Objects`, `Wearables & Time`).
   - 60 synthetic user personas + 1 cold-start visitor (`user_cold_start`) generating ~2,800+ timestamped implicit feedback events (`view`, `search_click`, `cart`, `purchase`).
   - 16 graded search evaluation queries (`qrels`: 0/1/2) covering exact lexical terms, conceptual synonym gaps, and typos.

2. **Retrieval & Search Ranking (`backend/app/engine/bm25.py`, `semantic.py`, `hybrid_ranker.py`)**
   - **Lexical BM25+**: Multi-field Okapi BM25+ index (title `3.0x`, brand/category `2.2x`, tags `2.0x`, description `1.0x`) with suffix normalization and edit-distance spell correction.
   - **Dense Semantic Vector Engine**: 160-d L2-normalized embeddings fusing Word TF-IDF TruncatedSVD (`96-d`) and Subword Character N-Gram TruncatedSVD (`64-d`) with domain concept expansion.
   - **Hybrid Ranker**: Parallel retrieval fused with **Reciprocal Rank Fusion (RRF)** + normalized continuous feature reranking (BM25 + Semantic + User Personalization + Bayesian Quality Prior) + dynamic faceted filtering.

3. **Two-Stage Personalized Recommender (`backend/app/engine/recommender.py`)**
   - **Collaborative Filtering**: Implicit User × Item weighted matrix (`TruncatedSVD` latent factors with dynamic live-session fold-in + Item-Item cosine similarity).
   - **Content-Based Filtering**: Exponentially recency-decayed weighted user profile vector over dense item embeddings.
   - **Cold-Start & MMR Diversification**: Smooth cold-start popularity fallback that adapts immediately on the first click/cart/purchase, followed by **Maximal Marginal Relevance (MMR)** reranking (`λ` tunable live in UI).
   - **Item-to-Item Recommendations**: Similar Objects (content + co-view) and Frequently Paired With (cross-subcategory co-occurrence).

4. **SQLite Persistence & Offline Evaluation (`backend/app/storage.py`, `backend/app/eval/metrics.py`)**
   - Live interaction events persist to `backend/data/interactions.db` and update user profiles in real time.
   - Offline benchmarks compare baselines vs hybrid models using `NDCG@5`, `NDCG@10`, `MRR@10`, `Recall@10`, `Precision@5`, `HitRate@10`, `Catalog Coverage`, and `Intra-List Diversity`.

## Quick Start

### 1. Backend (FastAPI + ML Engine)
```powershell
cd backend
uv sync --extra dev
uv run pytest -v
uv run uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (Vite proxies `/api/*` to `http://127.0.0.1:8000`).

## Production Deployment (Unified Frontend + ML Backend)

Because the search & recommender engine runs in Python (`scikit-learn`, `numpy`, `scipy`, SQLite) alongside the React UI, the cleanest deployment packages both into a single container where FastAPI serves `/api/*` and the built `frontend/dist` bundle.

### Option A: One-Click Render Blueprint (Recommended)
1. Push this repo to GitHub (`render.yaml` and `Dockerfile` are included at the root).
2. In [Render](https://render.com), choose **New → Blueprint** and connect your GitHub repository `Aryan717317/ATELIER-`.
3. Render automatically builds `Dockerfile` and deploys the unified web app + API with `/api/health` checks.

### Option B: Local / Self-Hosted Docker
```bash
docker build -t atelier-discovery .
docker run -p 8000:8000 atelier-discovery
```
Then open `http://localhost:8000`.

### Option C: Split Hosting (e.g., Vercel Frontend + Hosted Backend)
Set `VITE_API_BASE_URL` (e.g. `https://your-backend.onrender.com/api`) when building `frontend/` and deploy `frontend/dist` to Vercel or Netlify.
