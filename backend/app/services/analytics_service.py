"""Database-backed analytics, price comparisons, demand insights, and recommendations."""
from collections import defaultdict
from typing import Optional

from sqlalchemy import func

from ..extensions import db
from ..ml.price_predictor import predict_crop_price
from ..models import (
    Enquiry, Order, PriceHistory, Product, Review, SavedProduct,
    TransportGroup, TransportRequest, User,
)
from ..services.order_service import get_farmer_rating_stats, get_farmer_reviews_data
from ..services.serialization import serialize_enquiry, serialize_order, serialize_product
from ..services.transport_matching import find_matches_for_request


def get_farmer_analytics(farmer: User) -> dict:
    my_products = Product.query.filter(
        Product.farmer_id == farmer.id,
        Product.status != "removed",
    ).all()

    active_listings = [p for p in my_products if p.status == "available"]
    total_inventory = sum(float(p.quantity) for p in active_listings)

    sold_qty = (
        db.session.query(func.coalesce(func.sum(Order.total_quantity), 0))
        .filter(Order.farmer_id == farmer.id, Order.status.in_(("accepted", "processing", "ready_for_pickup", "completed")))
        .scalar()
    )
    total_revenue = (
        db.session.query(func.coalesce(func.sum(Order.total_amount), 0))
        .filter(Order.farmer_id == farmer.id, Order.status.in_(("accepted", "processing", "ready_for_pickup", "completed")))
        .scalar()
    )
    pending_enquiries_count = Enquiry.query.filter_by(farmer_id=farmer.id, status="pending").count()

    # Crop distribution (by inventory & listing count)
    crop_dist = defaultdict(lambda: {"crop": "", "listings": 0, "quantity": 0.0})
    for p in my_products:
        entry = crop_dist[p.name]
        entry["crop"] = p.name
        entry["listings"] += 1
        if p.status == "available":
            entry["quantity"] += float(p.quantity)

    # Sales trend by month
    orders = Order.query.filter_by(farmer_id=farmer.id).order_by(Order.created_at.asc()).all()
    sales_by_month = defaultdict(lambda: {"month": "", "orders": 0, "amount": 0.0, "quantity": 0.0})
    for o in orders:
        mkey = o.created_at.strftime("%Y-%m")
        entry = sales_by_month[mkey]
        entry["month"] = mkey
        entry["orders"] += 1
        if o.status != "cancelled":
            entry["amount"] += float(o.total_amount)
            entry["quantity"] += float(o.total_quantity)

    # Listing activity by month
    listings_by_month = defaultdict(lambda: {"month": "", "count": 0})
    for p in my_products:
        mkey = p.created_at.strftime("%Y-%m")
        listings_by_month[mkey]["month"] = mkey
        listings_by_month[mkey]["count"] += 1

    # Market insights for farmer's crops
    farmer_crops = sorted({p.name for p in my_products})
    market_insights = []
    recommendations = []

    for crop in farmer_crops:
        peer_prices = [
            float(p.price_per_unit)
            for p in Product.query.filter(
                Product.name == crop,
                Product.status == "available",
            ).all()
        ]
        my_crop_products = [p for p in active_listings if p.name == crop]
        avg_peer = round(sum(peer_prices) / len(peer_prices), 2) if peer_prices else None
        pred = predict_crop_price(crop, farmer.district)

        market_insights.append({
            "crop_name": crop,
            "my_price": float(my_crop_products[0].price_per_unit) if my_crop_products else None,
            "market_listed_avg": avg_peer,
            "market_listed_min": min(peer_prices) if peer_prices else None,
            "market_listed_max": max(peer_prices) if peer_prices else None,
            "recommended_estimate": pred.get("estimated_price"),
            "estimate_note": pred.get("disclaimer"),
        })

        for p in my_crop_products:
            if avg_peer and float(p.price_per_unit) > avg_peer * 1.15:
                recommendations.append({
                    "type": "pricing",
                    "title": f"Review {p.name} pricing",
                    "detail": (
                        f"Your listing ({p.price_per_unit}/{p.unit}) is more than 15% above the current "
                        f"AgriFinAI average ({avg_peer}/{p.unit})."
                    ),
                })

    # Stock and low-enquiry recommendations
    for p in my_products:
        if p.status == "available" and float(p.quantity) <= 50:
            recommendations.append({
                "type": "stock",
                "title": f"Low stock on {p.name}",
                "detail": f"Only {float(p.quantity)} {p.unit} remaining. Update inventory if you harvested more.",
            })
        elif p.status == "sold_out":
            recommendations.append({
                "type": "stock",
                "title": f"{p.name} is sold out",
                "detail": "Mark as available with fresh stock or archive this listing.",
            })
        if p.status == "available":
            enq_count = Enquiry.query.filter_by(product_id=p.id).count()
            if enq_count == 0:
                recommendations.append({
                    "type": "visibility",
                    "title": f"No enquiries yet for {p.name}",
                    "detail": "Consider adding clear photos, variety details, or checking nearby prices.",
                })

    # Transport matching recommendation
    open_treqs = TransportRequest.query.filter_by(farmer_id=farmer.id, status="open").all()
    for treq in open_treqs:
        matches = find_matches_for_request(treq)
        if matches["groups"]:
            top = matches["groups"][0]
            recommendations.append({
                "type": "transport",
                "title": f"Compatible shared transport group to {top['destination']}",
                "detail": f"{top['summary']} ({top['remaining_capacity']} kg space available).",
            })
            break

    recent_enquiries = (
        Enquiry.query.filter_by(farmer_id=farmer.id)
        .order_by(Enquiry.created_at.desc())
        .limit(5)
        .all()
    )

    reviews_data = (
        get_farmer_reviews_data(farmer.id)
        if farmer.is_farmer
        else {"summary": {"avg_rating": None, "review_count": 0, "breakdown": {}}, "items": []}
    )

    return {
        "summary": {
            "active_listings": len(active_listings),
            "total_listings": len(my_products),
            "total_products_sold": float(sold_qty or 0),
            "total_revenue": float(total_revenue or 0),
            "pending_enquiries": pending_enquiries_count,
            "total_listed_inventory": round(total_inventory, 2),
            "avg_rating": reviews_data["summary"]["avg_rating"],
            "review_count": reviews_data["summary"]["review_count"],
        },
        "charts": {
            "crop_distribution": list(crop_dist.values()),
            "sales_trends": list(sales_by_month.values()),
            "listing_activity": list(listings_by_month.values()),
        },
        "market_insights": market_insights,
        "recommendations": recommendations[:8],
        "recent_activity": [serialize_enquiry(e) for e in recent_enquiries],
        "rating_summary": reviews_data["summary"],
        "recent_reviews": reviews_data["items"][:8],
    }


def get_buyer_analytics(buyer: User) -> dict:
    saved_rows = SavedProduct.query.filter_by(buyer_id=buyer.id).order_by(SavedProduct.created_at.desc()).all()
    saved_ids = [s.product_id for s in saved_rows]
    saved_products = (
        Product.query.filter(Product.id.in_(saved_ids), Product.status != "removed").all()
        if saved_ids else []
    )

    my_enquiries = (
        Enquiry.query.filter_by(buyer_id=buyer.id)
        .order_by(Enquiry.created_at.desc())
        .all()
    )
    my_orders = (
        Order.query.filter_by(buyer_id=buyer.id)
        .order_by(Order.created_at.desc())
        .all()
    )

    pending_enquiries = [e for e in my_enquiries if e.status == "pending"]
    accepted_orders = [o for o in my_orders if o.status in ("accepted", "processing", "ready_for_pickup")]
    completed_orders = [o for o in my_orders if o.status == "completed"]

    # Recommended products: available listings in buyer's district or matching saved/enquired crops
    preferred_crops = {p.name for p in saved_products} | {
        e.product.name for e in my_enquiries if e.product
    }
    available_q = Product.query.filter(Product.status == "available", Product.quantity > 0)
    candidates = available_q.order_by(Product.created_at.desc()).limit(24).all()
    recommended = sorted(
        candidates,
        key=lambda p: (
            0 if p.name in preferred_crops else 1,
            0 if p.farmer and p.farmer.district == buyer.district else 1,
            -p.id,
        ),
    )[:6]

    rating_map = get_farmer_rating_stats(
        [p.farmer_id for p in saved_products] + [p.farmer_id for p in recommended]
    )

    return {
        "summary": {
            "saved_products": len(saved_products),
            "pending_enquiries": len(pending_enquiries),
            "accepted_orders": len(accepted_orders),
            "completed_orders": len(completed_orders),
            "total_enquiries": len(my_enquiries),
        },
        "saved_products": [
            serialize_product(p, buyer.latitude, buyer.longitude, is_saved=True, farmer_rating=rating_map.get(p.farmer_id))
            for p in saved_products
        ],
        "recommended_products": [
            serialize_product(
                p, buyer.latitude, buyer.longitude, is_saved=(p.id in saved_ids),
                farmer_rating=rating_map.get(p.farmer_id),
            )
            for p in recommended
        ],
        "recent_enquiries": [serialize_enquiry(e) for e in my_enquiries[:5]],
        "recent_orders": [serialize_order(o) for o in my_orders[:5]],
    }


def get_market_analytics(crop_name: Optional[str] = None, district: Optional[str] = None) -> dict:
    available_crops = sorted({
        r[0] for r in db.session.query(Product.name).filter(Product.status != "removed").distinct().all()
    } | {
        r[0] for r in db.session.query(PriceHistory.crop_name).distinct().all()
    })

    selected_crop = crop_name or (available_crops[0] if available_crops else "Tomato")

    # 1. Farmer-listed prices on AgriFinAI for the selected crop
    listed_query = Product.query.filter(
        func.lower(Product.name) == selected_crop.lower(),
        Product.status == "available",
    )
    if district:
        listed_query = listed_query.join(User, Product.farmer_id == User.id).filter(User.district == district)
    listed_products = listed_query.order_by(Product.price_per_unit.asc()).all()

    prices = [float(p.price_per_unit) for p in listed_products]
    if prices:
        min_p = min(prices)
        max_p = max(prices)
        avg_p = round(sum(prices) / len(prices), 2)
        variation = round(max_p - min_p, 2)
        variation_pct = round((variation / avg_p) * 100, 1) if avg_p > 0 else 0.0
    else:
        min_p = max_p = avg_p = variation = variation_pct = None

    comp_ratings = get_farmer_rating_stats([p.farmer_id for p in listed_products])
    farmer_comparison = [
        {
            "product_id": p.id,
            "farmer_id": p.farmer_id,
            "farmer_name": p.farmer.full_name if p.farmer else None,
            "farm_name": p.farmer.farmer_profile.farm_name if p.farmer and p.farmer.farmer_profile else None,
            "farmer_rating": comp_ratings.get(p.farmer_id, {"avg_rating": None, "review_count": 0}),
            "district": p.farmer.district if p.farmer else None,
            "variety": p.variety,
            "quality_grade": p.quality_grade,
            "price_per_unit": float(p.price_per_unit),
            "unit": p.unit,
            "quantity": float(p.quantity),
        }
        for p in listed_products
    ]

    # 2. Historical market data (synthetic demo data clearly labelled)
    hist_q = PriceHistory.query.filter(func.lower(PriceHistory.crop_name) == selected_crop.lower())
    if district:
        hist_q = hist_q.filter(PriceHistory.district == district)
    hist_rows = hist_q.order_by(PriceHistory.recorded_date.asc()).all()

    hist_by_date = defaultdict(list)
    hist_by_district = defaultdict(list)
    for r in hist_rows:
        hist_by_date[r.recorded_date.isoformat()].append(float(r.recorded_price))
        hist_by_district[r.district].append(float(r.recorded_price))

    historical_series = [
        {
            "date": d,
            "avg_price": round(sum(vals) / len(vals), 2),
        }
        for d, vals in sorted(hist_by_date.items())
    ]

    district_comparison = []
    all_districts = sorted(
        set(hist_by_district.keys())
        | {p.farmer.district for p in listed_products if p.farmer}
    )
    for dist in all_districts:
        d_listed = [float(p.price_per_unit) for p in listed_products if p.farmer and p.farmer.district == dist]
        d_hist = hist_by_district.get(dist, [])
        district_comparison.append({
            "district": dist,
            "listed_avg": round(sum(d_listed) / len(d_listed), 2) if d_listed else None,
            "historical_avg": round(sum(d_hist) / len(d_hist), 2) if d_hist else None,
        })

    # 3. Demand analysis from enquiries & orders
    popular_rows = (
        db.session.query(
            Product.name,
            func.count(Enquiry.id).label("enquiry_count"),
            func.coalesce(func.sum(Enquiry.requested_quantity), 0).label("requested_qty"),
        )
        .join(Enquiry, Enquiry.product_id == Product.id)
        .group_by(Product.name)
        .order_by(func.count(Enquiry.id).desc())
        .limit(8)
        .all()
    )
    popular_crops = [
        {"crop": r[0], "enquiry_count": int(r[1]), "requested_quantity": float(r[2])}
        for r in popular_rows
    ]

    district_demand_rows = (
        db.session.query(User.district, func.count(Enquiry.id))
        .join(Enquiry, Enquiry.buyer_id == User.id)
        .group_by(User.district)
        .order_by(func.count(Enquiry.id).desc())
        .all()
    )
    district_demand = [
        {"district": r[0], "enquiry_count": int(r[1])}
        for r in district_demand_rows
    ]

    enq_trend = defaultdict(int)
    for e in Enquiry.query.order_by(Enquiry.created_at.asc()).all():
        enq_trend[e.created_at.strftime("%Y-%m")] += 1
    enquiry_volume_trend = [{"month": m, "count": c} for m, c in sorted(enq_trend.items())]

    # 4. ML estimate
    prediction = predict_crop_price(selected_crop, district or "Ernakulam")

    return {
        "available_crops": available_crops,
        "selected_crop": selected_crop,
        "selected_district": district,
        "listed_prices": {
            "source_label": "Prices listed by farmers on AgriFinAI",
            "count": len(farmer_comparison),
            "min_price": min_p,
            "max_price": max_p,
            "avg_price": avg_p,
            "variation": variation,
            "variation_pct": variation_pct,
            "listings": farmer_comparison,
        },
        "historical_market_data": {
            "source_label": "Historical market data (synthetic demo dataset)",
            "data_source": hist_rows[-1].data_source if hist_rows else "No historical data",
            "series": historical_series,
            "district_comparison": district_comparison,
        },
        "model_estimate": {
            "source_label": "Model-generated estimate (Scikit-learn)",
            **prediction,
        },
        "demand_analysis": {
            "popular_crops": popular_crops,
            "district_interest": district_demand,
            "enquiry_volume_trend": enquiry_volume_trend,
        },
    }
