import os
import subprocess
import sys
from pathlib import Path

from tests.test_auth import register_user


def test_public_pages_render_and_dashboard_guards(client):
    for path in ("/", "/login", "/register", "/marketplace", "/price-insights", "/nearby-farmers"):
        r = client.get(path)
        assert r.status_code == 200, f"Failed rendering {path}"

    home_html = client.get("/").data.decode("utf-8")
    assert "themeToggleBtn" in home_html
    assert "theme.js" in home_html
    assert "/marketplace?category=Vegetables" in home_html

    # Unauthenticated dashboard redirect
    assert client.get("/farmer/dashboard").status_code == 302
    assert client.get("/buyer/dashboard").status_code == 302
    assert client.get("/admin/dashboard").status_code == 302

    # Authenticated farmer can render farmer dashboard, cannot render buyer/admin dashboards
    register_user(client, role="farmer", email="pagef@test.in", phone="9000000801")
    assert client.get("/farmer/dashboard").status_code == 200
    assert client.get("/buyer/dashboard").status_code == 302
    assert client.get("/admin/dashboard").status_code == 302

    # Create a product and verify product detail page renders
    p = client.post("/api/products", json={
        "name": "Banana", "category": "Fruits", "quantity": 50, "price_per_unit": 45
    }).json["product"]
    assert client.get(f"/products/{p['id']}").status_code == 200

    # Malayalam localization renders cleanly in HTML
    client.put("/api/auth/language", json={"language": "ml"})
    home_ml = client.get("/")
    assert home_ml.status_code == 200
    assert "വിപണി" in home_ml.data.decode("utf-8")


def test_seed_script_repeatable_and_full_acceptance_workflow(tmp_path, monkeypatch):
    """Verify Alembic migrations + repeatable seed.py + full end-to-end acceptance criteria."""
    db_file = tmp_path / "acceptance.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_file}"
    env["FLASK_ENV"] = "development"

    root = Path(__file__).resolve().parents[2]
    seed_script = root / "database" / "seed.py"

    # Run seed twice to confirm idempotency (no duplicates)
    r1 = subprocess.run([sys.executable, str(seed_script)], cwd=str(root), env=env, capture_output=True, text=True)
    assert r1.returncode == 0, r1.stderr
    r2 = subprocess.run([sys.executable, str(seed_script)], cwd=str(root), env=env, capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    assert "users=14 products=25 transport_requests=10 groups=4 enquiries=10" in r2.stdout

    # Now boot the Flask app against that seeded DB and run the Section 28 acceptance checks
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    from config import DevelopmentConfig
    monkeypatch.setattr(DevelopmentConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{db_file}")
    from app import create_app
    app = create_app("development")
    app.config["WTF_CSRF_ENABLED"] = False
    c = app.test_client()

    # Verify health & seeded analytics + ML
    assert c.get("/api/health").status_code == 200
    mkt = c.get("/api/analytics/market?crop=Tomato").json
    assert mkt["model_estimate"]["metrics"] is not None
    assert mkt["listed_prices"]["count"] >= 2

    # Log in as demo farmer -> create product -> log out
    assert c.post("/api/auth/login", json={"email": "farmer@agrifinai.demo", "password": "demo123"}).status_code == 200
    assert c.get("/farmer/dashboard").status_code == 200
    new_p = c.post("/api/products", json={
        "name": "Ginger", "category": "Spices", "variety": "Organic", "quantity": 120, "price_per_unit": 130
    }).json["product"]
    c.post("/api/auth/logout")

    # Log in as demo buyer -> find product -> send enquiry -> log out
    assert c.post("/api/auth/login", json={"email": "buyer@agrifinai.demo", "password": "demo123"}).status_code == 200
    assert c.get("/buyer/dashboard").status_code == 200
    found = c.get("/api/marketplace?q=Ginger").json
    assert any(item["id"] == new_p["id"] for item in found["items"])
    enq = c.post("/api/enquiries", json={"product_id": new_p["id"], "requested_quantity": 20}).json["enquiry"]
    c.post("/api/auth/logout")

    # Farmer accepts enquiry -> order visible in both dashboards
    c.post("/api/auth/login", json={"email": "farmer@agrifinai.demo", "password": "demo123"})
    acc = c.put(f"/api/enquiries/{enq['id']}/status", json={"status": "accepted"})
    assert acc.status_code == 200 and acc.json["order"] is not None
    c.post("/api/auth/logout")

    # Admin logs in & inspects dashboard
    assert c.post("/api/auth/login", json={"email": "admin@agrifinai.demo", "password": "demo123"}).status_code == 200
    assert c.get("/admin/dashboard").status_code == 200
    adm_stats = c.get("/api/admin/dashboard").json["stats"]
    assert adm_stats["total_users"] == 14
    assert adm_stats["active_transport_groups"] == 4
