import io

from PIL import Image

from tests.test_auth import register_user


def _make_png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(23, 77, 53)).save(buf, format="PNG")
    buf.seek(0)
    return buf


def test_product_crud_image_upload_and_ownership(client):
    register_user(client, role="farmer", email="f1@test.in", phone="9000000101", district="Palakkad")

    # Invalid price / quantity rejected
    bad = client.post("/api/products", json={
        "name": "Tomato", "category": "Vegetables", "quantity": 0, "price_per_unit": 25
    })
    assert bad.status_code == 400
    bad2 = client.post("/api/products", json={
        "name": "Tomato", "category": "Vegetables", "quantity": 10, "price_per_unit": -5
    })
    assert bad2.status_code == 400

    # Create with multipart image upload
    r = client.post("/api/products", data={
        "name": "Tomato",
        "category": "Vegetables",
        "variety": "Hybrid",
        "quantity": "200",
        "unit": "kg",
        "price_per_unit": "22",
        "quality_grade": "A",
        "images": (_make_png_bytes(), "tomato.png"),
    }, content_type="multipart/form-data")
    assert r.status_code == 201
    prod = r.json["product"]
    pid = prod["id"]
    assert len(prod["images"]) == 1
    assert prod["images"][0]["url"].startswith("/uploads/products/")

    # Invalid image format rejected
    bad_img = client.post(f"/api/products/{pid}/images", data={
        "images": (io.BytesIO(b"not-an-image"), "malware.txt"),
    }, content_type="multipart/form-data")
    assert bad_img.status_code == 400

    # Updating quantity to 0 marks sold_out automatically; restocking restores available
    upd0 = client.put(f"/api/products/{pid}", json={"quantity": 0})
    assert upd0.status_code == 200 and upd0.json["product"]["status"] == "sold_out"
    upd1 = client.put(f"/api/products/{pid}", json={"quantity": 150})
    assert upd1.status_code == 200 and upd1.json["product"]["status"] == "available"

    # Different farmer cannot modify or delete
    client.post("/api/auth/logout")
    register_user(client, role="farmer", email="f2@test.in", phone="9000000102", district="Ernakulam")
    unauth = client.put(f"/api/products/{pid}", json={"price_per_unit": 99})
    assert unauth.status_code == 403
    unauth_del = client.delete(f"/api/products/{pid}")
    assert unauth_del.status_code == 403

    # Original owner can delete
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"email": "f1@test.in", "password": "password123"})
    d = client.delete(f"/api/products/{pid}")
    assert d.status_code == 200


def test_marketplace_search_filters_sorting_pagination_and_nearby(client):
    register_user(client, role="farmer", email="pal@test.in", phone="9000000111", district="Palakkad")
    client.post("/api/products", json={"name": "Tomato", "category": "Vegetables", "quantity": 100, "price_per_unit": 24, "quality_grade": "A"})
    client.post("/api/products", json={"name": "Rice", "category": "Grains", "quantity": 500, "price_per_unit": 45, "quality_grade": "A"})
    client.post("/api/auth/logout")

    register_user(client, role="farmer", email="ekm@test.in", phone="9000000112", district="Ernakulam")
    client.post("/api/products", json={"name": "Tomato", "category": "Vegetables", "quantity": 300, "price_per_unit": 20, "quality_grade": "B"})
    client.post("/api/products", json={"name": "Banana", "category": "Fruits", "quantity": 150, "price_per_unit": 48, "quality_grade": "A"})
    client.post("/api/auth/logout")

    # Search + sort by lowest price
    res = client.get("/api/marketplace?q=Tomato&sort=price_asc")
    assert res.status_code == 200
    assert res.json["total"] == 2
    assert res.json["items"][0]["price_per_unit"] == 20.0
    assert res.json["items"][1]["price_per_unit"] == 24.0

    # Filter by district & quality
    res_f = client.get("/api/marketplace?district=Palakkad&quality=A&min_price=30")
    assert res_f.json["total"] == 1
    assert res_f.json["items"][0]["name"] == "Rice"

    # Pagination
    res_p = client.get("/api/marketplace?page=1&per_page=2")
    assert len(res_p.json["items"]) == 2
    assert res_p.json["pages"] == 2

    # Nearby farmers within 25 km of Ernakulam
    nearby = client.get("/api/marketplace/nearby-farmers?ref_district=Ernakulam&radius_km=25&crop=Tomato")
    assert nearby.status_code == 200
    assert nearby.json["total"] == 1
    assert nearby.json["farmers"][0]["district"] == "Ernakulam"
