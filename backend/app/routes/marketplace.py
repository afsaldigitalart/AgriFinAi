"""Marketplace search, filtering, sorting, price comparison, and nearby farmers API."""
from flask import Blueprint, jsonify, request
from flask_login import current_user
from sqlalchemy import func, or_

from ..extensions import db
from ..models import Product, SavedProduct, User
from ..services.analytics_service import get_market_analytics
from ..services.order_service import get_farmer_rating_stats
from ..services.serialization import serialize_product
from ..utils.geo import KERALA_DISTRICTS, coords_for_district, haversine_km
from ..utils.validators import parse_decimal, parse_pagination
from ._helpers import handle_api_errors

marketplace_bp = Blueprint("marketplace", __name__)


def _resolve_reference_coords():
    lat = request.args.get("lat")
    lon = request.args.get("lon")
    if lat and lon:
        try:
            return float(lat), float(lon)
        except ValueError:
            pass
    district = request.args.get("ref_district") or request.args.get("district")
    if district:
        dlat, dlon = coords_for_district(district)
        if dlat is not None:
            return dlat, dlon
    if current_user.is_authenticated and current_user.latitude is not None:
        return float(current_user.latitude), float(current_user.longitude)
    return None, None


def _run_marketplace_query():
    page, per_page = parse_pagination(request.args, default_per_page=12)
    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    district = (request.args.get("district") or "").strip()
    quality = (request.args.get("quality") or "").strip().upper()
    availability = (request.args.get("availability") or "available").strip().lower()
    sort_by = (request.args.get("sort") or "newest").strip().lower()

    min_price = parse_decimal(request.args.get("min_price"), "min_price", required=False, non_negative=True)
    max_price = parse_decimal(request.args.get("max_price"), "max_price", required=False, non_negative=True)
    min_qty = parse_decimal(request.args.get("min_qty"), "min_qty", required=False, non_negative=True)
    radius_km_raw = parse_decimal(request.args.get("radius_km"), "radius_km", required=False, positive=True)
    radius_km = float(radius_km_raw) if radius_km_raw is not None else None

    query = Product.query.join(User, Product.farmer_id == User.id).filter(
        Product.status != "removed",
        User.is_active.is_(True),
    )

    if availability == "available":
        query = query.filter(Product.status == "available", Product.quantity > 0)
    elif availability in ("sold_out", "inactive"):
        query = query.filter(Product.status == availability)

    if q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(
                Product.name.ilike(pattern),
                Product.variety.ilike(pattern),
                Product.description.ilike(pattern),
            )
        )
    if category:
        query = query.filter(func.lower(Product.category) == category.lower())
    if district:
        query = query.filter(func.lower(User.district) == district.lower())
    if quality in ("A", "B", "C"):
        query = query.filter(Product.quality_grade == quality)
    if min_price is not None:
        query = query.filter(Product.price_per_unit >= min_price)
    if max_price is not None:
        query = query.filter(Product.price_per_unit <= max_price)
    if min_qty is not None:
        query = query.filter(Product.quantity >= min_qty)

    ref_lat, ref_lon = _resolve_reference_coords()
    saved_ids = set()
    if current_user.is_authenticated:
        saved_ids = {
            s.product_id for s in SavedProduct.query.filter_by(buyer_id=current_user.id).all()
        }

    # Distance sorting, rating sorting, or radius filtering requires Python enrichment
    if sort_by in ("distance", "rating_desc") or radius_km is not None:
        if ref_lat is None or ref_lon is None:
            ref_lat, ref_lon = KERALA_DISTRICTS["Ernakulam"]
        rows = query.all()
        rating_map = get_farmer_rating_stats([p.farmer_id for p in rows])
        enriched = []
        for p in rows:
            item = serialize_product(
                p,
                ref_lat,
                ref_lon,
                is_saved=(p.id in saved_ids),
                farmer_rating=rating_map.get(p.farmer_id),
            )
            if radius_km is not None and (item["distance_km"] is None or item["distance_km"] > radius_km):
                continue
            enriched.append(item)
        if sort_by == "price_asc":
            enriched.sort(key=lambda x: x["price_per_unit"])
        elif sort_by == "price_desc":
            enriched.sort(key=lambda x: x["price_per_unit"], reverse=True)
        elif sort_by == "rating_desc":
            enriched.sort(
                key=lambda x: (
                    x["farmer_rating"]["avg_rating"] if x["farmer_rating"] and x["farmer_rating"]["avg_rating"] is not None else -1,
                    x["farmer_rating"]["review_count"] if x["farmer_rating"] else 0,
                ),
                reverse=True,
            )
        elif sort_by == "distance":
            enriched.sort(key=lambda x: (x["distance_km"] is None, x["distance_km"] or 99999))
        else:
            enriched.sort(key=lambda x: x["created_at"] or "", reverse=True)

        total = len(enriched)
        pages = max(1, (total + per_page - 1) // per_page)
        start = (page - 1) * per_page
        items = enriched[start:start + per_page]
    else:
        if sort_by == "price_asc":
            query = query.order_by(Product.price_per_unit.asc())
        elif sort_by == "price_desc":
            query = query.order_by(Product.price_per_unit.desc())
        else:
            query = query.order_by(Product.created_at.desc(), Product.id.desc())

        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        rating_map = get_farmer_rating_stats([p.farmer_id for p in pagination.items])
        items = [
            serialize_product(
                p,
                ref_lat,
                ref_lon,
                is_saved=(p.id in saved_ids),
                farmer_rating=rating_map.get(p.farmer_id),
            )
            for p in pagination.items
        ]
        total = pagination.total
        pages = pagination.pages

    categories = sorted({
        r[0] for r in db.session.query(Product.category).filter(Product.status != "removed").distinct().all()
    })
    return jsonify(
        items=items,
        total=total,
        page=page,
        pages=pages,
        per_page=per_page,
        categories=categories,
        districts=list(KERALA_DISTRICTS.keys()),
    )


@marketplace_bp.get("/api/marketplace")
@handle_api_errors
def marketplace_list():
    return _run_marketplace_query()


@marketplace_bp.get("/api/marketplace/search")
@handle_api_errors
def marketplace_search():
    return _run_marketplace_query()


@marketplace_bp.get("/api/marketplace/compare")
@handle_api_errors
def marketplace_compare():
    crop = (request.args.get("crop") or "").strip() or None
    district = (request.args.get("district") or "").strip() or None
    return jsonify(get_market_analytics(crop_name=crop, district=district))


@marketplace_bp.get("/api/marketplace/nearby-farmers")
@handle_api_errors
def nearby_farmers():
    ref_lat, ref_lon = _resolve_reference_coords()
    if ref_lat is None or ref_lon is None:
        ref_lat, ref_lon = KERALA_DISTRICTS["Ernakulam"]

    radius_raw = parse_decimal(request.args.get("radius_km") or "50", "radius_km", required=False, positive=True)
    radius_km = float(radius_raw) if radius_raw is not None else 50.0
    crop = (request.args.get("crop") or "").strip().lower()
    district = (request.args.get("district") or "").strip().lower()

    farmers = User.query.filter_by(role="farmer", is_active=True).all()
    rating_map = get_farmer_rating_stats([f.id for f in farmers])
    results = []
    for f in farmers:
        if district and f.district.lower() != district:
            continue
        dist = haversine_km(ref_lat, ref_lon, f.latitude, f.longitude)
        if dist is not None and dist > radius_km:
            continue
        active_products = Product.query.filter_by(farmer_id=f.id, status="available").all()
        if crop:
            matching = [p for p in active_products if crop in p.name.lower()]
            if not matching:
                continue
        else:
            matching = active_products

        results.append({
            "farmer_id": f.id,
            "full_name": f.full_name,
            "farm_name": f.farmer_profile.farm_name if f.farmer_profile else f"{f.full_name}'s Farm",
            "primary_crops": f.farmer_profile.primary_crops if f.farmer_profile else "",
            "district": f.district,
            "state": f.state,
            "latitude": float(f.latitude) if f.latitude is not None else None,
            "longitude": float(f.longitude) if f.longitude is not None else None,
            "distance_km": dist,
            "active_listings": len(active_products),
            "farmer_rating": rating_map.get(f.id, {"avg_rating": None, "review_count": 0}),
            "products": [
                {
                    "id": p.id,
                    "name": p.name,
                    "price_per_unit": float(p.price_per_unit),
                    "unit": p.unit,
                    "quantity": float(p.quantity),
                }
                for p in matching[:4]
            ],
        })

    results.sort(key=lambda x: (x["distance_km"] is None, x["distance_km"] or 99999))
    return jsonify(
        reference={"latitude": ref_lat, "longitude": ref_lon, "radius_km": radius_km},
        farmers=results,
        total=len(results),
    )
