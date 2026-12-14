from tests.test_auth import register_user


def test_enquiries_orders_overselling_prevention_and_notifications(client):
    register_user(client, role="farmer", email="f@ord.in", phone="9000000201")
    prod = client.post("/api/products", json={
        "name": "Cardamom", "category": "Spices", "quantity": 100, "price_per_unit": 1800, "quality_grade": "A"
    }).json["product"]
    pid = prod["id"]
    client.post("/api/auth/logout")

    # Buyer 1 submits enquiry for 70 kg; Buyer 2 submits enquiry for 50 kg
    register_user(client, role="buyer", email="b1@ord.in", phone="9000000202")
    bad_qty = client.post("/api/enquiries", json={"product_id": pid, "requested_quantity": 120})
    assert bad_qty.status_code == 409

    e1 = client.post("/api/enquiries", json={"product_id": pid, "requested_quantity": 70, "message": "Lot 1"}).json["enquiry"]
    client.post("/api/auth/logout")

    register_user(client, role="buyer", email="b2@ord.in", phone="9000000203")
    e2 = client.post("/api/enquiries", json={"product_id": pid, "requested_quantity": 50, "message": "Lot 2"}).json["enquiry"]
    client.post("/api/auth/logout")

    # Farmer logs in, checks notifications, accepts e1 (stock -> 30)
    client.post("/api/auth/login", json={"email": "f@ord.in", "password": "password123"})
    notifs = client.get("/api/notifications").json
    assert notifs["unread_count"] == 2

    acc1 = client.put(f"/api/enquiries/{e1['id']}/status", json={"status": "accepted"})
    assert acc1.status_code == 200
    oid = acc1.json["order"]["id"]

    # Accepting e2 (50 kg) must fail with 409 because only 30 kg remain -> prevents overselling!
    acc2 = client.put(f"/api/enquiries/{e2['id']}/status", json={"status": "accepted"})
    assert acc2.status_code == 409

    # Reject e2
    rej2 = client.put(f"/api/enquiries/{e2['id']}/status", json={"status": "rejected"})
    assert rej2.status_code == 200 and rej2.json["enquiry"]["status"] == "rejected"

    # Advance order lifecycle -> completed
    assert client.put(f"/api/orders/{oid}/status", json={"status": "processing"}).status_code == 200
    assert client.put(f"/api/orders/{oid}/status", json={"status": "completed"}).status_code == 200

    # Mark all notifications read
    assert client.put("/api/notifications/read-all").json["unread_count"] == 0

    # Buyer 1 checks notification & submits review
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"email": "b1@ord.in", "password": "password123"})
    b_notifs = client.get("/api/notifications").json
    assert b_notifs["unread_count"] >= 2
    rev = client.post(f"/api/orders/{oid}/review", json={"rating": 5, "comment": "Top quality cardamom"})
    assert rev.status_code == 201
