def register_user(client, role="farmer", email="f1@test.in", phone="9111111111", **extra):
    payload = {
        "full_name": "Test User",
        "email": email,
        "phone": phone,
        "password": "password123",
        "role": role,
        "district": "Palakkad",
        "state": "Kerala",
    }
    if role == "farmer":
        payload.setdefault("farm_name", "Green Farm")
    elif role == "buyer":
        payload.setdefault("business_name", "Fresh Mart")
        payload.setdefault("buyer_category", "Retailer")
    payload.update(extra)
    return client.post("/api/auth/register", json=payload)


def test_register_and_login_flow(client):
    r = register_user(client, role="farmer", email="anil@test.in", phone="9000000010")
    assert r.status_code == 201
    assert r.json["user"]["role"] == "farmer"

    me = client.get("/api/auth/me")
    assert me.status_code == 200 and me.json["authenticated"] is True

    out = client.post("/api/auth/logout")
    assert out.status_code == 200

    me2 = client.get("/api/auth/me")
    assert me2.json["authenticated"] is False

    bad = client.post("/api/auth/login", json={"email": "anil@test.in", "password": "wrong"})
    assert bad.status_code == 401

    good = client.post("/api/auth/login", json={"email": "anil@test.in", "password": "password123"})
    assert good.status_code == 200 and good.json["user"]["email"] == "anil@test.in"


def test_duplicate_registration_and_admin_signup_blocked(client):
    r1 = register_user(client, role="buyer", email="b1@test.in", phone="9000000011")
    assert r1.status_code == 201

    r2 = register_user(client, role="buyer", email="b1@test.in", phone="9000000012")
    assert r2.status_code == 409

    r3 = register_user(client, role="admin", email="hack@test.in", phone="9000000013")
    assert r3.status_code == 400


def test_role_restrictions_and_language_switch(client):
    register_user(client, role="buyer", email="buyer1@test.in", phone="9000000014")

    # Buyer cannot create products or access admin dashboard
    prod_resp = client.post("/api/products", json={
        "name": "Tomato", "category": "Vegetables", "quantity": 100, "price_per_unit": 20
    })
    assert prod_resp.status_code == 403

    adm_resp = client.get("/api/admin/dashboard")
    assert adm_resp.status_code == 403

    # Switch language to Malayalam and verify persistence
    lang_resp = client.put("/api/auth/language", json={"language": "ml"})
    assert lang_resp.status_code == 200
    assert lang_resp.json["language"] == "ml"
    assert "വിപണി" in lang_resp.json["translations"]["nav_marketplace"]
