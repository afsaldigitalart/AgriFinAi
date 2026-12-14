"""Repeatable demo-data seeder for AgriFinAI.

Usage (from the project root, with the virtualenv active):
    python database/seed.py            # apply migrations + insert demo data (safe to re-run)
    python database/seed.py --reset    # DROP ALL TABLES, re-run migrations, re-seed

All demo records are looked up by a natural key first, so running the script
repeatedly never creates duplicates. Prices are SYNTHETIC demo values and are
labelled as such; they are not official market prices.
"""
import argparse
import random
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from flask_migrate import upgrade  # noqa: E402

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    BuyerProfile, Enquiry, FarmerProfile, Notification, Order, PriceHistory,
    Product, Review, TransportGroup, TransportMember, TransportRequest, User,
)
from app.services.cost_allocation import allocate_costs  # noqa: E402

DEMO_PASSWORD = "demo123"  # local demonstration only
DEMO_SOURCE = "AgriFinAI synthetic demo data (not official market prices)"

D = {  # approximate Kerala district-centre coordinates
    "Thiruvananthapuram": (8.5241, 76.9366), "Kollam": (8.8932, 76.6141),
    "Alappuzha": (9.4981, 76.3388), "Kottayam": (9.5916, 76.5222),
    "Idukki": (9.8494, 76.9717), "Ernakulam": (9.9816, 76.2999),
    "Thrissur": (10.5276, 76.2144), "Palakkad": (10.7867, 76.6548),
    "Malappuram": (11.0510, 76.0711), "Kozhikode": (11.2588, 75.7804),
    "Wayanad": (11.6854, 76.1320), "Kannur": (11.8745, 75.3704),
}

FARMERS = [  # email, name, district, farm, crops
    ("farmer@agrifinai.demo", "Anil Kumar", "Palakkad", "Anil Green Acres", "Tomato, Onion, Rice"),
    ("sreedevi@agrifinai.demo", "Sreedevi Nair", "Thrissur", "Sreedevi Organic Farm", "Banana, Coconut"),
    ("joseph@agrifinai.demo", "Joseph Mathew", "Idukki", "Hill Spice Estate", "Cardamom, Ginger, Turmeric"),
    ("fathima@agrifinai.demo", "Fathima Beevi", "Malappuram", "Beevi Farms", "Green Chilli, Tapioca"),
    ("rajan@agrifinai.demo", "Rajan Pillai", "Kollam", "Pillai Tapioca Fields", "Tapioca, Banana"),
    ("thomas@agrifinai.demo", "Thomas Varghese", "Kottayam", "Varghese Pineapple Farm", "Pineapple, Coconut"),
    ("lakshmi@agrifinai.demo", "Lakshmi Menon", "Wayanad", "Menon Spice Gardens", "Ginger, Turmeric"),
    ("suresh@agrifinai.demo", "Suresh Babu", "Ernakulam", "Babu Vegetable Farm", "Tomato, Potato, Onion"),
]
BUYERS = [
    ("buyer@agrifinai.demo", "Meera Traders", "Ernakulam", "Meera Traders Kochi", "Wholesaler"),
    ("kochifresh@agrifinai.demo", "Rahul Das", "Ernakulam", "Kochi Fresh Mart", "Retailer"),
    ("hotelsagar@agrifinai.demo", "Sagar Shetty", "Thiruvananthapuram", "Hotel Sagar", "Restaurant"),
    ("calicutexports@agrifinai.demo", "Nasar Ali", "Kozhikode", "Calicut Spice Exports", "Exporter"),
    ("tvmcoop@agrifinai.demo", "Geetha Raj", "Thiruvananthapuram", "TVM Consumer Co-op", "Cooperative"),
]
ADMIN = ("admin@agrifinai.demo", "Platform Admin", "Thiruvananthapuram")

# crop, category, unit, base price (Rs/unit, demo)
CROPS = {
    "Tomato": ("Vegetables", "kg", 24), "Onion": ("Vegetables", "kg", 32),
    "Potato": ("Vegetables", "kg", 30), "Banana": ("Fruits", "kg", 45),
    "Coconut": ("Plantation", "piece", 32), "Ginger": ("Spices", "kg", 120),
    "Turmeric": ("Spices", "kg", 90), "Green Chilli": ("Vegetables", "kg", 60),
    "Rice": ("Grains", "kg", 42), "Tapioca": ("Roots & Tubers", "kg", 22),
    "Pineapple": ("Fruits", "kg", 38), "Cardamom": ("Spices", "kg", 1800),
}

# farmer email, crop, variety, qty, price, grade
PRODUCTS = [
    ("farmer@agrifinai.demo", "Tomato", "Hybrid", 800, 22, "A"),
    ("farmer@agrifinai.demo", "Onion", "Red", 1200, 30, "A"),
    ("farmer@agrifinai.demo", "Rice", "Matta (Palakkadan)", 2500, 44, "A"),
    ("sreedevi@agrifinai.demo", "Banana", "Nendran", 600, 48, "A"),
    ("sreedevi@agrifinai.demo", "Coconut", "West Coast Tall", 3000, 31, "A"),
    ("sreedevi@agrifinai.demo", "Banana", "Robusta", 450, 36, "B"),
    ("joseph@agrifinai.demo", "Cardamom", "Njallani Green", 80, 1750, "A"),
    ("joseph@agrifinai.demo", "Ginger", "Rio de Janeiro", 300, 115, "A"),
    ("joseph@agrifinai.demo", "Turmeric", "Alleppey Finger", 250, 88, "A"),
    ("fathima@agrifinai.demo", "Green Chilli", "Ujwala", 200, 58, "A"),
    ("fathima@agrifinai.demo", "Tapioca", "Sree Vijaya", 1500, 21, "B"),
    ("fathima@agrifinai.demo", "Tomato", "Local", 400, 25, "B"),
    ("rajan@agrifinai.demo", "Tapioca", "M4", 2000, 20, "A"),
    ("rajan@agrifinai.demo", "Banana", "Palayankodan", 350, 40, "B"),
    ("rajan@agrifinai.demo", "Coconut", "Dwarf", 1800, 29, "B"),
    ("thomas@agrifinai.demo", "Pineapple", "Mauritius", 900, 36, "A"),
    ("thomas@agrifinai.demo", "Pineapple", "Kew", 500, 33, "B"),
    ("thomas@agrifinai.demo", "Coconut", "Tall", 2200, 33, "A"),
    ("lakshmi@agrifinai.demo", "Ginger", "Wayanad Local", 400, 125, "A"),
    ("lakshmi@agrifinai.demo", "Turmeric", "Prabha", 300, 92, "A"),
    ("lakshmi@agrifinai.demo", "Cardamom", "Malabar", 60, 1820, "A"),
    ("suresh@agrifinai.demo", "Tomato", "Arka Rakshak", 1000, 20, "A"),
    ("suresh@agrifinai.demo", "Potato", "Kufri Jyoti", 900, 29, "A"),
    ("suresh@agrifinai.demo", "Onion", "Bellary Red", 1500, 33, "B"),
    ("suresh@agrifinai.demo", "Green Chilli", "Local", 150, 62, "A"),
]

# farmer, pickup district, destination, date offset, crop, qty, vehicle cap, est. cost
TRANSPORT = [
    ("farmer@agrifinai.demo", "Palakkad", "Ernakulam", 3, "Tomato", 500, 2000, 6500),
    ("suresh@agrifinai.demo", "Ernakulam", "Ernakulam", 3, "Potato", 600, 2000, 6500),
    ("sreedevi@agrifinai.demo", "Thrissur", "Ernakulam", 3, "Banana", 450, 2000, 6500),
    ("fathima@agrifinai.demo", "Malappuram", "Kozhikode", 4, "Green Chilli", 150, 1500, 3800),
    ("lakshmi@agrifinai.demo", "Wayanad", "Kozhikode", 4, "Ginger", 300, 1500, 3800),
    ("rajan@agrifinai.demo", "Kollam", "Thiruvananthapuram", 5, "Tapioca", 900, 2500, 5200),
    ("thomas@agrifinai.demo", "Kottayam", "Thiruvananthapuram", 5, "Pineapple", 700, 2500, 5200),
    ("joseph@agrifinai.demo", "Idukki", "Ernakulam", 6, "Ginger", 250, 1200, 4800),
    ("farmer@agrifinai.demo", "Palakkad", "Thrissur", 7, "Rice", 1000, 3000, 4200),
    ("sreedevi@agrifinai.demo", "Thrissur", "Kozhikode", 8, "Coconut", 800, 2000, 7000),
]
# groups: creator email, destination, members (indices into TRANSPORT)
GROUPS = [
    ("farmer@agrifinai.demo", "Ernakulam", [0, 1, 2]),
    ("fathima@agrifinai.demo", "Kozhikode", [3, 4]),
    ("rajan@agrifinai.demo", "Thiruvananthapuram", [5, 6]),
    ("joseph@agrifinai.demo", "Ernakulam", [7]),
]

# buyer email, farmer email, crop, qty, final status, message
ENQUIRIES = [
    ("buyer@agrifinai.demo", "farmer@agrifinai.demo", "Tomato", 300, "accepted", "Need weekly supply for our Kochi shop."),
    ("buyer@agrifinai.demo", "suresh@agrifinai.demo", "Potato", 400, "completed", "Please confirm delivery to Ernakulam."),
    ("kochifresh@agrifinai.demo", "sreedevi@agrifinai.demo", "Banana", 200, "accepted", "Nendran for our fruit counter."),
    ("hotelsagar@agrifinai.demo", "rajan@agrifinai.demo", "Tapioca", 500, "pending", "Can you deliver to Thiruvananthapuram?"),
    ("hotelsagar@agrifinai.demo", "thomas@agrifinai.demo", "Pineapple", 150, "rejected", "Need by Friday."),
    ("calicutexports@agrifinai.demo", "joseph@agrifinai.demo", "Cardamom", 20, "accepted", "Export-grade lot required."),
    ("calicutexports@agrifinai.demo", "lakshmi@agrifinai.demo", "Turmeric", 100, "pending", "Interested in monthly contract."),
    ("tvmcoop@agrifinai.demo", "sreedevi@agrifinai.demo", "Coconut", 600, "pending", "For co-op member distribution."),
    ("tvmcoop@agrifinai.demo", "fathima@agrifinai.demo", "Green Chilli", 50, "completed", "Trial order."),
    ("kochifresh@agrifinai.demo", "suresh@agrifinai.demo", "Onion", 350, "cancelled", "Plans changed, sorry."),
]


def notify(user, title, message, ntype):
    exists = Notification.query.filter_by(user_id=user.id, title=title, message=message).first()
    if not exists:
        db.session.add(Notification(user_id=user.id, title=title, message=message, notification_type=ntype))


def seed_users():
    users = {}
    for email, name, district, farm, crops in FARMERS:
        u = User.query.filter_by(email=email).first()
        if not u:
            lat, lng = D[district]
            u = User(
                email=email, full_name=name, role="farmer", district=district, state="Kerala",
                phone=f"90000{len(users) + 10001}", location=f"{district}, Kerala",
                latitude=Decimal(str(lat + random.uniform(-0.08, 0.08))).quantize(Decimal("0.000001")),
                longitude=Decimal(str(lng + random.uniform(-0.08, 0.08))).quantize(Decimal("0.000001")),
            )
            u.set_password(DEMO_PASSWORD)
            u.farmer_profile = FarmerProfile(farm_name=farm, farm_address=f"{district}, Kerala", primary_crops=crops)
            db.session.add(u)
        users[email] = u
    for email, name, district, business, category in BUYERS:
        u = User.query.filter_by(email=email).first()
        if not u:
            lat, lng = D[district]
            u = User(
                email=email, full_name=name, role="buyer", district=district, state="Kerala",
                phone=f"90000{len(users) + 10001}", location=f"{district}, Kerala",
                latitude=Decimal(str(lat)).quantize(Decimal("0.000001")),
                longitude=Decimal(str(lng)).quantize(Decimal("0.000001")),
            )
            u.set_password(DEMO_PASSWORD)
            u.buyer_profile = BuyerProfile(business_name=business, buyer_category=category, delivery_address=f"{district}, Kerala")
            db.session.add(u)
        users[email] = u
    email, name, district = ADMIN
    u = User.query.filter_by(email=email).first()
    if not u:
        lat, lng = D[district]
        u = User(email=email, full_name=name, role="admin", district=district, state="Kerala",
                 phone="9000010099", latitude=Decimal(str(lat)), longitude=Decimal(str(lng)))
        u.set_password(DEMO_PASSWORD)
        db.session.add(u)
    users[email] = u
    db.session.flush()
    return users


def seed_products(users):
    products = {}
    for femail, crop, variety, qty, price, grade in PRODUCTS:
        farmer = users[femail]
        p = Product.query.filter_by(farmer_id=farmer.id, name=crop, variety=variety).first()
        if not p:
            category, unit, _ = CROPS[crop]
            today = date.today()
            p = Product(
                farmer_id=farmer.id, name=crop, category=category, variety=variety,
                description=f"Fresh {variety} {crop.lower()} from {farmer.district}. Demo listing.",
                quantity=Decimal(qty), unit=unit, price_per_unit=Decimal(price), quality_grade=grade,
                harvest_date=today - timedelta(days=2), availability_date=today,
                latitude=farmer.latitude, longitude=farmer.longitude,
                pickup_location=f"{farmer.district}, Kerala", status="available",
            )
            db.session.add(p)
        products[(femail, crop)] = p
    db.session.flush()
    return products


def seed_price_history():
    rng = random.Random(42)
    existing = {(r.crop_name, r.district, r.recorded_date) for r in
                db.session.query(PriceHistory.crop_name, PriceHistory.district, PriceHistory.recorded_date)
                .filter_by(data_source=DEMO_SOURCE)}
    markets = {"Ernakulam": "Ernakulam Market (demo)", "Thrissur": "Thrissur Market (demo)",
               "Thiruvananthapuram": "Chalai Market (demo)"}
    today = date.today().replace(day=1)
    added = 0
    for crop, (_, unit, base) in CROPS.items():
        for district, market in markets.items():
            for m in range(24, 0, -1):
                month = (today.year * 12 + today.month - 1 - m)
                d = date(month // 12, month % 12 + 1, 15)
                if (crop, district, d) in existing:
                    continue
                season = 1 + 0.12 * ((d.month % 12) / 6 - 1) * (1 if crop in ("Tomato", "Onion", "Green Chilli") else 0.4)
                price = round(base * season * (1 + rng.uniform(-0.08, 0.08)) * (1 + (24 - m) * 0.004), 2)
                db.session.add(PriceHistory(crop_name=crop, district=district, market_name=market,
                                            recorded_price=Decimal(str(price)), unit=unit,
                                            recorded_date=d, data_source=DEMO_SOURCE))
                added += 1
    return added


def seed_transport(users):
    requests = []
    for femail, pickup, dest, offset, crop, qty, cap, cost in TRANSPORT:
        farmer = users[femail]
        pdate = date.today() + timedelta(days=offset)
        r = TransportRequest.query.filter_by(farmer_id=farmer.id, product_type=crop, destination=f"{dest} Market").first()
        if not r:
            r = TransportRequest(
                farmer_id=farmer.id, pickup_location=f"{pickup}, Kerala",
                pickup_latitude=Decimal(str(D[pickup][0])), pickup_longitude=Decimal(str(D[pickup][1])),
                destination=f"{dest} Market",
                destination_latitude=Decimal(str(D[dest][0])), destination_longitude=Decimal(str(D[dest][1])),
                pickup_date=pdate, product_type=crop, quantity=Decimal(qty), unit="kg",
                estimated_vehicle_capacity=Decimal(cap), estimated_cost=Decimal(cost),
                notes="Estimated cost for coordination only; not a booking.", status="open",
            )
            db.session.add(r)
        requests.append(r)
    db.session.flush()

    for creator_email, dest, idxs in GROUPS:
        creator = users[creator_email]
        first = requests[idxs[0]]
        g = TransportGroup.query.filter_by(creator_id=creator.id, destination=first.destination).first()
        if g:
            continue
        loads = {requests[i].id: requests[i].quantity for i in idxs}
        total_load = sum(loads.values())
        g = TransportGroup(
            creator_id=creator.id, destination=first.destination,
            destination_latitude=first.destination_latitude, destination_longitude=first.destination_longitude,
            pickup_date=first.pickup_date, vehicle_capacity=first.estimated_vehicle_capacity,
            total_load=total_load, estimated_total_cost=first.estimated_cost, status="open",
        )
        db.session.add(g)
        db.session.flush()
        shares = allocate_costs(g.estimated_total_cost, loads)
        for i in idxs:
            r = requests[i]
            db.session.add(TransportMember(
                group_id=g.id, farmer_id=r.farmer_id, transport_request_id=r.id,
                allocated_load=r.quantity, estimated_contribution=shares[r.id],
                participation_status="confirmed" if r.farmer_id == creator.id else "joined",
            ))
            r.status = "grouped"
            member = db.session.get(User, r.farmer_id)
            notify(member, "Added to shared transport group",
                   f"You are part of a shared trip to {g.destination}. Costs are estimates only.",
                   "transport_group")


def seed_enquiries(users, products):
    for bemail, femail, crop, qty, status, msg in ENQUIRIES:
        buyer, farmer, product = users[bemail], users[femail], products[(femail, crop)]
        e = Enquiry.query.filter_by(buyer_id=buyer.id, product_id=product.id, message=msg).first()
        if e:
            continue
        enq_status = status if status in ("pending", "rejected", "cancelled") else "accepted"
        e = Enquiry(buyer_id=buyer.id, farmer_id=farmer.id, product_id=product.id,
                    requested_quantity=Decimal(qty), message=msg,
                    preferred_date=date.today() + timedelta(days=5), status=enq_status)
        db.session.add(e)
        db.session.flush()
        notify(farmer, "New purchase enquiry", f"{buyer.full_name} asked for {qty} {product.unit} of {crop}.", "enquiry")
        if status in ("accepted", "completed"):
            price = product.price_per_unit
            db.session.add(Order(enquiry_id=e.id, buyer_id=buyer.id, farmer_id=farmer.id,
                                 total_quantity=Decimal(qty), agreed_price=price,
                                 total_amount=price * Decimal(qty), status=status))
            product.quantity -= Decimal(qty)  # stock reflects accepted/completed orders
            notify(buyer, "Enquiry accepted", f"Your enquiry for {crop} was accepted.", "enquiry_accepted")
        elif status == "rejected":
            notify(buyer, "Enquiry rejected", f"Your enquiry for {crop} was rejected.", "enquiry_rejected")


def seed_reviews(users):
    # Reviews tied to completed demo orders
    completed_orders = Order.query.filter_by(status="completed").all()
    order_feedback = {
        "suresh@agrifinai.demo": (5, "Very fresh potatoes, properly graded and ready on time."),
        "fathima@agrifinai.demo": (4, "Good quality green chillies and courteous communication."),
    }
    for order in completed_orders:
        existing = Review.query.filter_by(reviewer_id=order.buyer_id, order_id=order.id).first()
        if existing:
            continue
        farmer = db.session.get(User, order.farmer_id)
        rating, comment = order_feedback.get(farmer.email if farmer else "", (5, "Smooth farm-direct trade."))
        db.session.add(Review(
            reviewer_id=order.buyer_id,
            reviewed_user_id=order.farmer_id,
            order_id=order.id,
            rating=rating,
            comment=comment,
        ))

    # Additional sample direct seller ratings so marketplace cards showcase ratings
    direct_samples = [
        ("kochifresh@agrifinai.demo", "farmer@agrifinai.demo", 5, "Cleanly packed Palakkad tomatoes and honest pricing."),
        ("hotelsagar@agrifinai.demo", "sreedevi@agrifinai.demo", 5, "Best Nendran bananas in Thrissur!"),
        ("calicutexports@agrifinai.demo", "joseph@agrifinai.demo", 5, "Aromatic Njallani cardamom with consistent grading."),
        ("buyer@agrifinai.demo", "lakshmi@agrifinai.demo", 4, "Fresh Wayanad ginger, quick response."),
    ]
    for b_email, f_email, rating, comment in direct_samples:
        buyer, farmer = users.get(b_email), users.get(f_email)
        if not buyer or not farmer:
            continue
        exists = Review.query.filter_by(reviewer_id=buyer.id, reviewed_user_id=farmer.id, order_id=None).first()
        if not exists:
            db.session.add(Review(
                reviewer_id=buyer.id,
                reviewed_user_id=farmer.id,
                order_id=None,
                rating=rating,
                comment=comment,
            ))


def run(reset: bool):
    app = create_app()
    with app.app_context():
        if reset:
            db.drop_all()
            db.session.execute(db.text("DROP TABLE IF EXISTS alembic_version"))
            db.session.commit()
            print("Dropped all tables.")
        upgrade(directory=str(BACKEND / "migrations"))
        random.seed(7)
        users = seed_users()
        products = seed_products(users)
        added = seed_price_history()
        seed_transport(users)
        seed_enquiries(users, products)
        db.session.flush()
        seed_reviews(users)
        db.session.commit()
        print(f"Seed complete. users={User.query.count()} products={Product.query.count()} "
              f"transport_requests={TransportRequest.query.count()} groups={TransportGroup.query.count()} "
              f"enquiries={Enquiry.query.count()} orders={Order.query.count()} reviews={Review.query.count()} "
              f"price_rows={PriceHistory.query.count()} (+{added}) notifications={Notification.query.count()}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="drop all tables before seeding")
    run(ap.parse_args().reset)
