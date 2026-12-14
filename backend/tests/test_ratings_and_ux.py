from tests.test_auth import register_user


def test_seller_ratings_direct_and_order_flow(client):
    f1 = register_user(client, role="farmer", email="f1@rate.in", phone="9000000901").json["user"]["id"]
    p1 = client.post("/api/products", json={
        "name": "Tomato", "category": "Vegetables", "quantity": 100, "price_per_unit": 25, "quality_grade": "A"
    }).json["product"]
    client.post("/api/auth/logout")

    f2 = register_user(client, role="farmer", email="f2@rate.in", phone="9000000902").json["user"]["id"]
    p2 = client.post("/api/products", json={
        "name": "Tomato", "category": "Vegetables", "quantity": 100, "price_per_unit": 28, "quality_grade": "A"
    }).json["product"]
    client.post("/api/auth/logout")

    # Buyer registers and submits direct seller ratings
    register_user(client, role="buyer", email="b1@rate.in", phone="9000000903")

    # Invalid ratings rejected
    bad = client.post(f"/api/farmers/{f1}/reviews", json={"rating": 6, "comment": "Too high"})
    assert bad.status_code == 400

    r1 = client.post(f"/api/farmers/{f1}/reviews", json={"rating": 3, "comment": "Okay quality"})
    assert r1.status_code == 201
    assert r1.json["summary"]["avg_rating"] == 3.0
    assert r1.json["summary"]["review_count"] == 1

    # Updating direct seller rating by same buyer updates instead of duplicating
    r1_upd = client.post(f"/api/farmers/{f1}/reviews", json={"rating": 5, "comment": "Much better batch!"})
    assert r1_upd.status_code == 200
    assert r1_upd.json["summary"]["avg_rating"] == 5.0
    assert r1_upd.json["summary"]["review_count"] == 1

    # Rate f2 lower so sorting by rating_desc puts f1 first
    r2 = client.post(f"/api/farmers/{f2}/reviews", json={"rating": 2, "comment": "Late pickup"})
    assert r2.status_code == 201

    mkt = client.get("/api/marketplace?sort=rating_desc").json
    assert mkt["items"][0]["farmer_id"] == f1
    assert mkt["items"][0]["farmer_rating"]["avg_rating"] == 5.0
    assert mkt["items"][1]["farmer_rating"]["avg_rating"] == 2.0

    # Product detail & nearby farmers expose rating
    prod_res = client.get(f"/api/products/{p1['id']}").json["product"]
    assert prod_res["farmer_rating"]["avg_rating"] == 5.0
    nearby = client.get("/api/marketplace/nearby-farmers?radius_km=200").json
    f1_entry = next(x for x in nearby["farmers"] if x["farmer_id"] == f1)
    assert f1_entry["farmer_rating"]["avg_rating"] == 5.0

    # Public GET reviews endpoint returns breakdown
    rev_list = client.get(f"/api/farmers/{f1}/reviews")
    assert rev_list.status_code == 200
    assert rev_list.json["summary"]["breakdown"]["5"] == 1
    assert rev_list.json["items"][0]["comment"] == "Much better batch!"

    # Farmer cannot post a seller review (buyer role required) and receives notification
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"email": "f1@rate.in", "password": "password123"})
    forbidden = client.post(f"/api/farmers/{f2}/reviews", json={"rating": 4})
    assert forbidden.status_code in (302, 403)
    farmer_dash = client.get("/api/analytics/farmer").json
    assert farmer_dash["summary"]["avg_rating"] == 5.0
    assert farmer_dash["summary"]["review_count"] == 1
    assert len(farmer_dash["recent_reviews"]) == 1


def test_buyer_login_emoji_cursor_and_role_ui_modes(client):
    from app.routes.auth import BUYER_CURSOR_EMOJIS

    register_user(client, role="farmer", email="f@ui.in", phone="9000000911")
    f_html = client.get("/farmer/dashboard").data.decode("utf-8")
    assert "af-practical-mode" in f_html
    assert "textSizeToggleBtn" in f_html
    assert "fSpeakSummaryBtn" in f_html
    client.post("/api/auth/logout")

    # Buyer registration & repeated logins assign valid fruit/veggie emojis
    reg_res = client.post("/api/auth/register", json={
        "full_name": "Buyer Cursor",
        "email": "b@ui.in",
        "phone": "9000000912",
        "password": "password123",
        "role": "buyer",
        "district": "Ernakulam",
        "business_name": "Cursor Mart",
        "buyer_category": "Retailer",
    })
    assert reg_res.status_code == 201
    emoji1 = reg_res.json["cursor_emoji"]
    assert emoji1 in BUYER_CURSOR_EMOJIS

    b_html = client.get("/buyer/dashboard").data.decode("utf-8")
    assert "af-buyer-fancy" in b_html
    assert "af-buyer-cursor" in b_html
    assert "af-responsive-table" in b_html
    assert "AGRIFINAI_CURSOR_EMOJI" in b_html

    # Log out and back in -> assigns a fresh cursor emoji
    client.post("/api/auth/logout")
    login_res = client.post("/api/auth/login", json={"email": "b@ui.in", "password": "password123"})
    assert login_res.status_code == 200
    emoji2 = login_res.json["cursor_emoji"]
    assert emoji2 in BUYER_CURSOR_EMOJIS
