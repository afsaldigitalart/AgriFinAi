from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Product, TransportGroup, User
from app.services.cost_allocation import allocate_costs


def make_user(email="a@x.in", role="farmer", phone="9000000001"):
    u = User(full_name="A", email=email, phone=phone, role=role, district="Palakkad")
    u.set_password("demo123")
    db.session.add(u)
    db.session.commit()
    return u


def test_health_endpoint(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json["database"] == "connected"


def test_password_is_hashed(app):
    u = make_user()
    assert u.password_hash != "demo123"
    assert u.check_password("demo123") and not u.check_password("wrong")


def test_unique_email_and_phone(app):
    make_user()
    db.session.add(User(full_name="B", email="a@x.in", phone="9000000002", role="buyer",
                        district="Kollam", password_hash="x"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_invalid_role_rejected(app):
    db.session.add(User(full_name="B", email="b@x.in", phone="9000000003", role="hacker",
                        district="Kollam", password_hash="x"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


@pytest.mark.parametrize("qty,price", [(-1, 10), (5, 0), (5, -3)])
def test_product_constraints(app, qty, price):
    f = make_user()
    db.session.add(Product(farmer_id=f.id, name="Tomato", category="Vegetables",
                           quantity=qty, price_per_unit=price, unit="kg", quality_grade="A"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_group_load_cannot_exceed_capacity(app):
    f = make_user()
    db.session.add(TransportGroup(creator_id=f.id, destination="Kochi", destination_latitude=9.9,
                                  destination_longitude=76.2, pickup_date=date.today(),
                                  vehicle_capacity=1000, total_load=1200, estimated_total_cost=5000))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_cost_allocation_proportional_and_exact():
    shares = allocate_costs(6500, {"a": 500, "b": 600, "c": 450})
    assert sum(shares.values()) == Decimal("6500.00")
    assert shares["b"] > shares["a"] > shares["c"]
    even = allocate_costs(1000, {"a": 1, "b": 1, "c": 1})
    assert sum(even.values()) == Decimal("1000.00")  # rounding remainder is not lost
