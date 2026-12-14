"""Unit and integration tests for BM25, Semantic Search, Hybrid Recommender, Evaluation, and FastAPI endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_and_users(tmp_path):
    app = create_app(db_path=tmp_path / "test.db")
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert data["catalog_size"] == 240
        assert data["users"] == 61  # 60 personas + 1 cold_start

        users = client.get("/api/users").json()
        assert users[0]["user_id"] == "user_cold_start"
        assert users[0]["interaction_count"] == 0


def test_hybrid_search_and_typo_tolerance(tmp_path):
    app = create_app(db_path=tmp_path / "test.db")
    with TestClient(app) as client:
        # Semantic query with conceptual gap ("airplane", "quiet")
        res = client.get("/api/search", params={"q": "quiet headphones for airplane travel", "mode": "hybrid"})
        assert res.status_code == 200
        body = res.json()
        assert body["total_hits"] > 0
        top_cats = {r["product"]["category"] for r in body["results"][:5]}
        assert "Audio & Acoustics" in top_cats

        # Typo query ("headphnes") should auto-correct or retrieve headphones cleanly
        typo_res = client.get("/api/search", params={"q": "headphnes", "mode": "hybrid"})
        assert typo_res.status_code == 200
        typo_body = typo_res.json()
        assert typo_body["total_hits"] > 0
        assert typo_body["corrected_from"] == "headphnes"

        # Facet filtering
        fac_res = client.get(
            "/api/search",
            params={"q": "desk", "category": "Desk & Workspace", "max_price": 180, "in_stock_only": True},
        )
        assert fac_res.status_code == 200
        for item in fac_res.json()["results"]:
            assert item["product"]["category"] == "Desk & Workspace"
            assert item["product"]["price"] <= 180
            assert item["product"]["in_stock"] is True


def test_recommendations_and_realtime_adaptation(tmp_path):
    app = create_app(db_path=tmp_path / "test.db")
    with TestClient(app) as client:
        # Cold-start user initially has is_cold_start=True
        cold_home = client.get("/api/recommend/home", params={"user_id": "user_cold_start"}).json()
        assert cold_home["is_cold_start"] is True
        assert len(cold_home["shelves"]) >= 2

        # Find a coffee/home item and log a purchase event for the cold-start user
        search_coffee = client.get("/api/search", params={"q": "pour over coffee kettle"}).json()
        coffee_item_id = search_coffee["results"][0]["product"]["item_id"]

        ev_res = client.post(
            "/api/events",
            json={"user_id": "user_cold_start", "item_id": coffee_item_id, "event_type": "purchase"},
        )
        assert ev_res.status_code == 200

        # Cold-start user immediately adapts and is no longer cold-start!
        adapted_home = client.get("/api/recommend/home", params={"user_id": "user_cold_start"}).json()
        assert adapted_home["is_cold_start"] is False
        assert len(adapted_home["shelves"]) == 3
        for_you_cats = [r["product"]["category"] for r in adapted_home["shelves"][0]["items"][:5]]
        assert "Home Objects" in for_you_cats

        # Similar items endpoint
        sim = client.get(f"/api/recommend/similar/{coffee_item_id}").json()
        assert sim["anchor_item"]["item_id"] == coffee_item_id
        assert len(sim["similar_items"]) > 0
        assert len(sim["frequently_paired"]) > 0


def test_offline_evaluation_metrics(tmp_path):
    app = create_app(db_path=tmp_path / "test.db")
    with TestClient(app) as client:
        res = client.get("/api/evaluate")
        assert res.status_code == 200
        ev = res.json()
        assert ev["num_catalog_items"] == 240
        assert len(ev["search_benchmarks"]) == 4
        assert len(ev["recommender_benchmarks"]) == 4
        # Hybrid search should beat or match pure baselines with high NDCG
        hybrid_search = [m for m in ev["search_benchmarks"] if "Hybrid" in m["model_name"]][0]
        assert hybrid_search["ndcg_at_10"] > 0.65
        # Hybrid recommender should beat popularity baseline on HitRate@10
        pop_rec = [m for m in ev["recommender_benchmarks"] if "Popularity" in m["model_name"]][0]
        hyb_rec = [m for m in ev["recommender_benchmarks"] if "Two-Stage Hybrid" in m["model_name"]][0]
        assert hyb_rec["hit_rate_at_10"] > pop_rec["hit_rate_at_10"]


def test_spa_static_serving(tmp_path, monkeypatch):
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("<!doctype html><html><body>Atelier SPA</body></html>")
    monkeypatch.setenv("ATELIER_STATIC_DIR", str(dist_dir))

    app = create_app(db_path=tmp_path / "test.db")
    with TestClient(app) as client:
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert "Atelier SPA" in root_res.text

        unknown_api = client.get("/api/does-not-exist")
        assert unknown_api.status_code == 404
