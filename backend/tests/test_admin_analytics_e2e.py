from datetime import date, timedelta
from decimal import Decimal

from app.extensions import db
from app.models import PriceHistory, User
from tests.test_auth import register_user


def test_admin_analytics_ml_and_e2e(app, client):
    # Create an admin user directly in DB (as seed script does)
    with app.app_context():
        admin = User(
            full_name="Platform Admin", email="adm@test.in", phone="9000000999",
            role="admin", district="Thiruvananthapuram", state="Kerala", is_active=True,
        )
        admin.set_password("adminpass")
        db.session.add(admin)

        # Insert 30 PriceHistory rows so ML RandomForest & LinearRegression evaluate MAE/RMSE
        base_d = date.today() - timedelta(days=360)
        for i in range(30):
            db.session.add(PriceHistory(
                crop_name="Tomato",
                district="Ernakulam" if i % 2 == 0 else "Thrissur",
                market_name="Demo Market",
                recorded_price=Decimal(str(20 + (i % 6))),
                unit="kg",
                recorded_date=base_d + timedelta(days=i * 10),
                data_source="Test synthetic demo",
            ))
        db.session.commit()

    # Farmer & Buyer register and list/enquire
    register_user(client, role="farmer", email="f_e2e@test.in", phone="9000000401", district="Ernakulam")
    p_res = client.post("/api/products", json={
        "name": "Tomato", "category": "Vegetables", "quantity": 100, "price_per_unit": 24, "quality_grade": "A"
    })
    assert p_res.status_code == 201
    pid = p_res.json["product"]["id"]
    farmer_id = p_res.json["product"]["farmer_id"]
    client.post("/api/auth/logout")

    register_user(client, role="buyer", email="b_e2e@test.in", phone="9000000402", district="Ernakulam")
    # Report listing so admin can review
    rep = client.post(f"/api/products/{pid}/report", json={"reason": "Test moderation report"})
    assert rep.status_code == 201
    rid = rep.json["report_id"]

    # Check market intelligence & ML evaluation metrics
    mkt = client.get("/api/analytics/market?crop=Tomato").json
    assert mkt["listed_prices"]["avg_price"] == 24.0
    assert mkt["model_estimate"]["estimated_price"] is not None
    assert mkt["model_estimate"]["metrics"]["random_forest"]["mae"] >= 0
    assert mkt["model_estimate"]["metrics"]["linear_regression"]["rmse"] >= 0

    # Buyer cannot access admin routes
    assert client.get("/api/admin/users").status_code == 403
    client.post("/api/auth/logout")

    # Admin logs in and manages users, reports, and listings
    assert client.post("/api/auth/login", json={"email": "adm@test.in", "password": "adminpass"}).status_code == 200
    dash = client.get("/api/admin/dashboard").json
    assert dash["stats"]["total_farmers"] == 1
    assert dash["stats"]["total_buyers"] == 1
    assert dash["stats"]["open_reports"] == 1

    # Deactivate farmer
    deact = client.put(f"/api/admin/users/{farmer_id}/status", json={"is_active": False})
    assert deact.status_code == 200 and deact.json["user"]["is_active"] is False

    # Resolve report & remove product
    res_rep = client.put(f"/api/admin/reports/{rid}", json={"status": "resolved", "remove_product": True})
    assert res_rep.status_code == 200

    # Deactivated farmer cannot log in
    client.post("/api/auth/logout")
    blocked = client.post("/api/auth/login", json={"email": "f_e2e@test.in", "password": "password123"})
    assert blocked.status_code == 403
