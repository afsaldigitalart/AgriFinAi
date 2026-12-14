from datetime import date, timedelta

from tests.test_auth import register_user


def test_transport_matching_groups_capacity_and_cost_recalculation(client):
    d1 = (date.today() + timedelta(days=5)).isoformat()
    d_far = (date.today() + timedelta(days=12)).isoformat()

    # Farmer 1 in Palakkad going to Ernakulam Market (500 kg, cap 1000, est cost 6000)
    register_user(client, role="farmer", email="tf1@test.in", phone="9000000301", district="Palakkad")
    r1 = client.post("/api/transport/requests", json={
        "pickup_location": "Palakkad",
        "destination": "Ernakulam Market",
        "pickup_date": d1,
        "product_type": "Tomato",
        "quantity": 500,
        "estimated_vehicle_capacity": 1000,
        "estimated_cost": 6000,
    }).json["transport_request"]
    grp = client.post("/api/transport/groups", json={"transport_request_id": r1["id"]}).json["group"]
    gid = grp["id"]
    assert grp["total_load"] == 500.0
    assert grp["members"][0]["estimated_contribution"] == 6000.0
    client.post("/api/auth/logout")

    # Farmer 2 in Thrissur (compatible date, incompatible destination vs matching test)
    register_user(client, role="farmer", email="tf2@test.in", phone="9000000302", district="Thrissur")
    # Note: Palakkad to Thrissur is ~55 km (>25 km default pickup threshold), so let's test Ernakulam vs Thrissur or nearby coords
    # Let's create a compatible request near Palakkad (within 10 km) going to Ernakulam Market
    r2_compat = client.post("/api/transport/requests", json={
        "pickup_location": "Alathur, Palakkad",
        "pickup_latitude": 10.7500,
        "pickup_longitude": 76.6200,
        "destination": "Ernakulam Market",
        "pickup_date": d1,
        "product_type": "Onion",
        "quantity": 300,
        "estimated_vehicle_capacity": 1000,
        "estimated_cost": 6000,
    }).json["transport_request"]

    # Incompatible date request
    r2_bad_date = client.post("/api/transport/requests", json={
        "pickup_location": "Alathur, Palakkad",
        "pickup_latitude": 10.7500,
        "pickup_longitude": 76.6200,
        "destination": "Ernakulam Market",
        "pickup_date": d_far,
        "product_type": "Onion",
        "quantity": 300,
        "estimated_vehicle_capacity": 1000,
        "estimated_cost": 6000,
    }).json["transport_request"]

    # Exceeds remaining capacity (500 + 700 > 1000)
    r2_too_heavy = client.post("/api/transport/requests", json={
        "pickup_location": "Alathur, Palakkad",
        "pickup_latitude": 10.7500,
        "pickup_longitude": 76.6200,
        "destination": "Ernakulam Market",
        "pickup_date": d1,
        "product_type": "Rice",
        "quantity": 700,
        "estimated_vehicle_capacity": 1000,
        "estimated_cost": 6000,
    }).json["transport_request"]

    m_ok = client.get(f"/api/transport/matches?request_id={r2_compat['id']}").json
    assert any(g["group_id"] == gid for g in m_ok["groups"])

    m_date = client.get(f"/api/transport/matches?request_id={r2_bad_date['id']}").json
    assert not any(g["group_id"] == gid for g in m_date["groups"])

    m_cap = client.get(f"/api/transport/matches?request_id={r2_too_heavy['id']}").json
    assert not any(g["group_id"] == gid for g in m_cap["groups"])

    # Cannot join with oversized load
    over_join = client.post(f"/api/transport/groups/{gid}/join", json={"transport_request_id": r2_too_heavy["id"]})
    assert over_join.status_code == 409

    # Join with compatible 300 kg request -> total 800 kg, shares 500/800*6000=3750 and 300/800*6000=2250
    joined = client.post(f"/api/transport/groups/{gid}/join", json={"transport_request_id": r2_compat["id"]})
    assert joined.status_code == 200
    g_data = joined.json["group"]
    assert g_data["total_load"] == 800.0
    shares = {m["farmer_id"]: m["estimated_contribution"] for m in g_data["members"]}
    assert round(sum(shares.values()), 2) == 6000.0
    assert shares[r1["farmer_id"]] == 3750.0
    assert shares[r2_compat["farmer_id"]] == 2250.0

    # Duplicate membership prevented
    dup = client.post(f"/api/transport/groups/{gid}/join", json={"transport_request_id": r2_bad_date["id"]})
    assert dup.status_code == 409

    # Leave group before confirmation -> cost recalculates back to 6000 for Farmer 1
    left = client.post(f"/api/transport/groups/{gid}/leave")
    assert left.status_code == 200
    assert left.json["group"]["total_load"] == 500.0
    assert left.json["group"]["members"][0]["estimated_contribution"] == 6000.0
