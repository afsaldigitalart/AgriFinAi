"""Consistent JSON serializers for AgriFinAI models."""
from typing import Optional

from ..utils.geo import haversine_km


def _f(val) -> Optional[float]:
    return float(val) if val is not None else None


def _iso(val) -> Optional[str]:
    return val.isoformat() if val is not None else None


def serialize_user(user, include_private: bool = False) -> dict:
    data = {
        "id": user.id,
        "full_name": user.full_name,
        "role": user.role,
        "district": user.district,
        "state": user.state,
        "latitude": _f(user.latitude),
        "longitude": _f(user.longitude),
        "language": user.language,
        "is_active": user.is_active,
        "created_at": _iso(user.created_at),
    }
    if include_private:
        data.update({
            "email": user.email,
            "phone": user.phone,
            "location": user.location,
            "profile_image": f"/uploads/{user.profile_image}" if user.profile_image else None,
        })
    if user.farmer_profile:
        data["farmer_profile"] = {
            "farm_name": user.farmer_profile.farm_name,
            "primary_crops": user.farmer_profile.primary_crops,
            **({"farm_address": user.farmer_profile.farm_address} if include_private else {}),
        }
    if user.buyer_profile:
        data["buyer_profile"] = {
            "business_name": user.buyer_profile.business_name,
            "buyer_category": user.buyer_profile.buyer_category,
            **({"delivery_address": user.buyer_profile.delivery_address} if include_private else {}),
        }
    return data


def serialize_product(
    product,
    ref_lat=None,
    ref_lon=None,
    is_saved: bool = False,
    farmer_rating: Optional[dict] = None,
) -> dict:
    lat = _f(product.latitude)
    lon = _f(product.longitude)
    dist = haversine_km(ref_lat, ref_lon, lat, lon) if ref_lat is not None and ref_lon is not None else None
    farmer = product.farmer
    farm_name = farmer.farmer_profile.farm_name if farmer and farmer.farmer_profile else None
    rating_info = farmer_rating or {"avg_rating": None, "review_count": 0}
    return {
        "id": product.id,
        "farmer_id": product.farmer_id,
        "farmer_name": farmer.full_name if farmer else None,
        "farmer_district": farmer.district if farmer else None,
        "farm_name": farm_name,
        "farmer_rating": rating_info,
        "name": product.name,
        "category": product.category,
        "variety": product.variety,
        "description": product.description,
        "quantity": float(product.quantity),
        "unit": product.unit,
        "price_per_unit": float(product.price_per_unit),
        "quality_grade": product.quality_grade,
        "harvest_date": _iso(product.harvest_date),
        "availability_date": _iso(product.availability_date),
        "latitude": lat,
        "longitude": lon,
        "pickup_location": product.pickup_location,
        "status": product.status,
        "distance_km": dist,
        "is_saved": is_saved,
        "images": [
            {"id": img.id, "url": f"/uploads/{img.image_path}", "uploaded_at": _iso(img.uploaded_at)}
            for img in product.images
        ],
        "created_at": _iso(product.created_at),
        "updated_at": _iso(product.updated_at),
    }


def serialize_review(review) -> dict:
    reviewer = review.reviewer
    biz_name = reviewer.buyer_profile.business_name if reviewer and reviewer.buyer_profile else None
    product_name = (
        review.order.enquiry.product.name
        if review.order and review.order.enquiry and review.order.enquiry.product
        else None
    )
    return {
        "id": review.id,
        "reviewer_id": review.reviewer_id,
        "reviewer_name": reviewer.full_name if reviewer else "Verified Buyer",
        "reviewer_business": biz_name,
        "reviewer_district": reviewer.district if reviewer else None,
        "reviewed_user_id": review.reviewed_user_id,
        "order_id": review.order_id,
        "product_name": product_name,
        "verified_order": review.order_id is not None,
        "rating": int(review.rating),
        "comment": review.comment,
        "created_at": _iso(review.created_at),
    }


def serialize_enquiry(enquiry) -> dict:
    product = enquiry.product
    return {
        "id": enquiry.id,
        "buyer_id": enquiry.buyer_id,
        "buyer_name": enquiry.buyer.full_name if enquiry.buyer else None,
        "buyer_district": enquiry.buyer.district if enquiry.buyer else None,
        "buyer_phone": enquiry.buyer.phone if enquiry.buyer else None,
        "farmer_id": enquiry.farmer_id,
        "farmer_name": enquiry.farmer.full_name if enquiry.farmer else None,
        "farmer_district": enquiry.farmer.district if enquiry.farmer else None,
        "farmer_phone": enquiry.farmer.phone if enquiry.farmer else None,
        "product_id": enquiry.product_id,
        "product_name": product.name if product else None,
        "product_unit": product.unit if product else "kg",
        "product_price": float(product.price_per_unit) if product else None,
        "requested_quantity": float(enquiry.requested_quantity),
        "message": enquiry.message,
        "preferred_date": _iso(enquiry.preferred_date),
        "status": enquiry.status,
        "order_id": enquiry.order.id if enquiry.order else None,
        "created_at": _iso(enquiry.created_at),
    }


def serialize_order(order) -> dict:
    product = order.enquiry.product if order.enquiry else None
    rev = order.review
    return {
        "id": order.id,
        "enquiry_id": order.enquiry_id,
        "buyer_id": order.buyer_id,
        "buyer_name": order.buyer.full_name if order.buyer else None,
        "buyer_district": order.buyer.district if order.buyer else None,
        "buyer_phone": order.buyer.phone if order.buyer else None,
        "farmer_id": order.farmer_id,
        "farmer_name": order.farmer.full_name if order.farmer else None,
        "farmer_district": order.farmer.district if order.farmer else None,
        "farmer_phone": order.farmer.phone if order.farmer else None,
        "product_id": product.id if product else None,
        "product_name": product.name if product else None,
        "product_unit": product.unit if product else "kg",
        "total_quantity": float(order.total_quantity),
        "agreed_price": float(order.agreed_price),
        "total_amount": float(order.total_amount),
        "status": order.status,
        "has_review": rev is not None,
        "review": serialize_review(rev) if rev is not None else None,
        "created_at": _iso(order.created_at),
        "updated_at": _iso(order.updated_at),
    }


def serialize_transport_request(req) -> dict:
    return {
        "id": req.id,
        "farmer_id": req.farmer_id,
        "farmer_name": req.farmer.full_name if req.farmer else None,
        "farmer_district": req.farmer.district if req.farmer else None,
        "pickup_location": req.pickup_location,
        "pickup_latitude": _f(req.pickup_latitude),
        "pickup_longitude": _f(req.pickup_longitude),
        "destination": req.destination,
        "destination_latitude": _f(req.destination_latitude),
        "destination_longitude": _f(req.destination_longitude),
        "pickup_date": _iso(req.pickup_date),
        "product_type": req.product_type,
        "quantity": float(req.quantity),
        "unit": req.unit,
        "estimated_vehicle_capacity": float(req.estimated_vehicle_capacity),
        "estimated_cost": float(req.estimated_cost),
        "notes": req.notes,
        "status": req.status,
        "cost_disclaimer": "Estimate only for coordination; not a vehicle booking.",
        "created_at": _iso(req.created_at),
    }


def serialize_transport_group(group) -> dict:
    active_members = [m for m in group.members if m.participation_status != "left"]
    return {
        "id": group.id,
        "creator_id": group.creator_id,
        "creator_name": group.creator.full_name if group.creator else None,
        "destination": group.destination,
        "destination_latitude": _f(group.destination_latitude),
        "destination_longitude": _f(group.destination_longitude),
        "pickup_date": _iso(group.pickup_date),
        "vehicle_capacity": float(group.vehicle_capacity),
        "total_load": float(group.total_load),
        "remaining_capacity": float(group.vehicle_capacity - group.total_load),
        "estimated_total_cost": float(group.estimated_total_cost),
        "status": group.status,
        "member_count": len(active_members),
        "cost_disclaimer": "Estimate only for coordination; not a vehicle booking.",
        "members": [
            {
                "id": m.id,
                "farmer_id": m.farmer_id,
                "farmer_name": m.farmer.full_name if m.farmer else None,
                "farmer_district": m.farmer.district if m.farmer else None,
                "transport_request_id": m.transport_request_id,
                "product_type": m.transport_request.product_type if m.transport_request else None,
                "pickup_location": m.transport_request.pickup_location if m.transport_request else None,
                "allocated_load": float(m.allocated_load),
                "estimated_contribution": float(m.estimated_contribution),
                "participation_status": m.participation_status,
            }
            for m in active_members
        ],
        "created_at": _iso(group.created_at),
    }


def serialize_notification(notif) -> dict:
    return {
        "id": notif.id,
        "user_id": notif.user_id,
        "title": notif.title,
        "message": notif.message,
        "notification_type": notif.notification_type,
        "is_read": notif.is_read,
        "created_at": _iso(notif.created_at),
    }
