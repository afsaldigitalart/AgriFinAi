"""Transactional business logic for purchase enquiries and order lifecycle."""
from decimal import Decimal

from sqlalchemy import func

from ..extensions import db
from ..models import Enquiry, Order, Product, Review, User
from ..utils.validators import ValidationError, clean_str, parse_date, parse_decimal
from .notification_service import notify_user
from .serialization import serialize_review


class ConflictError(ValueError):
    """Raised when business state prevents an operation (e.g. insufficient stock)."""


class PermissionDeniedError(PermissionError):
    """Raised when an actor does not own or cannot manage the resource."""


def create_enquiry(buyer, data: dict) -> Enquiry:
    product_id = data.get("product_id")
    if not product_id:
        raise ValidationError("product_id is required", "product_id")

    product = db.session.get(Product, int(product_id))
    if not product or product.status == "removed":
        raise LookupError("Product not found")
    if product.farmer_id == buyer.id:
        raise ValidationError("You cannot enquire on your own listing", "product_id")
    if product.status != "available" or product.quantity <= 0:
        raise ConflictError("This product is currently unavailable")

    qty = parse_decimal(data.get("requested_quantity"), "requested_quantity", required=True, positive=True)
    if qty > product.quantity:
        raise ConflictError(
            f"Requested quantity ({qty}) exceeds available stock ({product.quantity} {product.unit})"
        )

    message = clean_str(data.get("message"), "message", required=False, max_len=2000)
    preferred_date = parse_date(data.get("preferred_date"), "preferred_date", required=False)

    enquiry = Enquiry(
        buyer_id=buyer.id,
        farmer_id=product.farmer_id,
        product_id=product.id,
        requested_quantity=qty,
        message=message,
        preferred_date=preferred_date,
        status="pending",
    )
    db.session.add(enquiry)
    notify_user(
        product.farmer_id,
        "New purchase enquiry",
        f"{buyer.full_name} requested {qty} {product.unit} of {product.name}.",
        "enquiry",
    )
    db.session.commit()
    return enquiry


def _lock_product(product_id: int) -> Product:
    """Lock product row during stock updates when supported by the database backend."""
    query = db.session.query(Product).filter(Product.id == product_id)
    if db.engine.dialect.name != "sqlite":
        query = query.with_for_update()
    product = query.first()
    if not product:
        raise LookupError("Product not found")
    return product


def update_enquiry_status(enquiry_id: int, actor, new_status: str) -> Enquiry:
    if new_status not in ("accepted", "rejected", "cancelled"):
        raise ValidationError("Invalid enquiry status", "status")

    enquiry = db.session.get(Enquiry, enquiry_id)
    if not enquiry:
        raise LookupError("Enquiry not found")

    if new_status == "cancelled":
        if actor.id != enquiry.buyer_id and not actor.is_admin:
            raise PermissionDeniedError("Only the buyer can cancel this enquiry")
        if enquiry.status != "pending":
            raise ConflictError("Only pending enquiries can be cancelled")
        enquiry.status = "cancelled"
        notify_user(
            enquiry.farmer_id,
            "Enquiry cancelled",
            f"{enquiry.buyer.full_name} cancelled the enquiry for {enquiry.product.name}.",
            "enquiry_cancelled",
        )
        db.session.commit()
        return enquiry

    # accept or reject: farmer (or admin) only
    if actor.id != enquiry.farmer_id and not actor.is_admin:
        raise PermissionDeniedError("Only the listing farmer can accept or reject this enquiry")
    if enquiry.status != "pending":
        raise ConflictError(f"Enquiry is already {enquiry.status}")

    if new_status == "rejected":
        enquiry.status = "rejected"
        notify_user(
            enquiry.buyer_id,
            "Enquiry rejected",
            f"Your enquiry for {enquiry.product.name} was rejected by {enquiry.farmer.full_name}.",
            "enquiry_rejected",
        )
        db.session.commit()
        return enquiry

    # Accepting enquiry: lock product, verify stock, deduct inventory, create Order atomically.
    product = _lock_product(enquiry.product_id)
    if product.status != "available":
        raise ConflictError("Product is no longer available")
    if product.quantity < enquiry.requested_quantity:
        raise ConflictError(
            f"Insufficient stock to accept: {product.quantity} {product.unit} remaining"
        )

    product.quantity = product.quantity - enquiry.requested_quantity
    if product.quantity <= Decimal("0"):
        product.quantity = Decimal("0.00")
        product.status = "sold_out"

    enquiry.status = "accepted"
    agreed_price = product.price_per_unit
    total_amount = (agreed_price * enquiry.requested_quantity).quantize(Decimal("0.01"))
    order = Order(
        enquiry_id=enquiry.id,
        buyer_id=enquiry.buyer_id,
        farmer_id=enquiry.farmer_id,
        total_quantity=enquiry.requested_quantity,
        agreed_price=agreed_price,
        total_amount=total_amount,
        status="accepted",
    )
    db.session.add(order)
    notify_user(
        enquiry.buyer_id,
        "Enquiry accepted",
        f"Your enquiry for {enquiry.requested_quantity} {product.unit} of {product.name} was accepted.",
        "enquiry_accepted",
    )
    db.session.commit()
    return enquiry


FARMER_ALLOWED_TRANSITIONS = {
    "accepted": {"processing", "ready_for_pickup", "completed", "cancelled"},
    "processing": {"ready_for_pickup", "completed", "cancelled"},
    "ready_for_pickup": {"completed", "cancelled"},
}


def update_order_status(order_id: int, actor, new_status: str) -> Order:
    if new_status not in ("processing", "ready_for_pickup", "completed", "cancelled"):
        raise ValidationError("Invalid order status", "status")

    order = db.session.get(Order, order_id)
    if not order:
        raise LookupError("Order not found")

    if actor.id not in (order.farmer_id, order.buyer_id) and not actor.is_admin:
        raise PermissionDeniedError("You cannot modify this order")

    if order.status in ("completed", "cancelled", "rejected"):
        raise ConflictError(f"Order is already {order.status}")

    if new_status == "cancelled":
        if actor.id == order.buyer_id and order.status not in ("pending", "accepted"):
            raise ConflictError("Buyers can only cancel orders before processing starts")
        # Restore product inventory if the listing still exists
        product = _lock_product(order.enquiry.product_id) if order.enquiry else None
        if product and product.status != "removed":
            product.quantity = product.quantity + order.total_quantity
            if product.status == "sold_out" and product.quantity > 0:
                product.status = "available"
        order.status = "cancelled"
        other_id = order.farmer_id if actor.id == order.buyer_id else order.buyer_id
        notify_user(
            other_id,
            "Order cancelled",
            f"Order #{order.id} has been cancelled.",
            "order_status",
        )
        db.session.commit()
        return order

    if actor.id != order.farmer_id and not actor.is_admin:
        raise PermissionDeniedError("Only the farmer can advance order progress")

    allowed = FARMER_ALLOWED_TRANSITIONS.get(order.status, set())
    if new_status not in allowed:
        raise ConflictError(f"Cannot transition order from '{order.status}' to '{new_status}'")

    order.status = new_status
    notify_user(
        order.buyer_id,
        "Order status updated",
        f"Order #{order.id} is now '{new_status.replace('_', ' ')}'.",
        "order_status",
    )
    db.session.commit()
    return order


def create_order_review(order_id: int, buyer, data: dict) -> Review:
    order = db.session.get(Order, order_id)
    if not order:
        raise LookupError("Order not found")
    if order.buyer_id != buyer.id:
        raise PermissionDeniedError("Only the buyer on this order can leave a review")
    if order.status != "completed":
        raise ConflictError("Reviews can only be submitted for completed orders")

    existing = Review.query.filter_by(reviewer_id=buyer.id, order_id=order.id).first()
    if existing:
        raise ConflictError("You have already reviewed this order")

    try:
        rating = int(data.get("rating"))
    except (TypeError, ValueError):
        raise ValidationError("rating must be an integer between 1 and 5", "rating")
    if rating < 1 or rating > 5:
        raise ValidationError("rating must be between 1 and 5", "rating")

    comment = clean_str(data.get("comment"), "comment", required=False, max_len=1000)
    review = Review(
        reviewer_id=buyer.id,
        reviewed_user_id=order.farmer_id,
        order_id=order.id,
        rating=rating,
        comment=comment,
    )
    db.session.add(review)
    notify_user(
        order.farmer_id,
        "New buyer rating received",
        f"{buyer.full_name} rated you {rating}/5 stars for Order #{order.id}.",
        "review",
    )
    db.session.commit()
    return review


def _parse_rating_value(raw_rating) -> int:
    try:
        rating = int(raw_rating)
    except (TypeError, ValueError):
        raise ValidationError("rating must be an integer between 1 and 5", "rating")
    if rating < 1 or rating > 5:
        raise ValidationError("rating must be between 1 and 5", "rating")
    return rating


def get_farmer_rating_stats(farmer_ids: list[int]) -> dict[int, dict]:
    """Batch-fetch average rating and review count for a set of farmer IDs."""
    unique_ids = sorted({int(fid) for fid in farmer_ids if fid is not None})
    stats = {fid: {"avg_rating": None, "review_count": 0} for fid in unique_ids}
    if not unique_ids:
        return stats

    rows = (
        db.session.query(
            Review.reviewed_user_id,
            func.avg(Review.rating),
            func.count(Review.id),
        )
        .filter(Review.reviewed_user_id.in_(unique_ids))
        .group_by(Review.reviewed_user_id)
        .all()
    )
    for fid, avg_val, cnt in rows:
        stats[int(fid)] = {
            "avg_rating": round(float(avg_val), 2) if avg_val is not None else None,
            "review_count": int(cnt or 0),
        }
    return stats


def get_farmer_reviews_data(farmer_id: int) -> dict:
    """Return seller rating summary, 1-5 star breakdown, and reviews for a farmer."""
    farmer = db.session.get(User, farmer_id)
    if not farmer or not farmer.is_farmer:
        raise LookupError("Farmer not found")

    reviews = (
        Review.query.filter_by(reviewed_user_id=farmer.id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .all()
    )
    breakdown = {str(star): 0 for star in range(1, 6)}
    total_score = 0
    for r in reviews:
        breakdown[str(r.rating)] = breakdown.get(str(r.rating), 0) + 1
        total_score += int(r.rating)

    count = len(reviews)
    avg_rating = round(total_score / count, 2) if count else None
    return {
        "farmer": {
            "id": farmer.id,
            "full_name": farmer.full_name,
            "farm_name": farmer.farmer_profile.farm_name if farmer.farmer_profile else f"{farmer.full_name}'s Farm",
            "district": farmer.district,
        },
        "summary": {
            "avg_rating": avg_rating,
            "review_count": count,
            "breakdown": breakdown,
        },
        "items": [serialize_review(r) for r in reviews],
    }


def create_or_update_seller_review(farmer_id: int, buyer, data: dict) -> tuple[Review, bool]:
    """Submit a buyer rating for a seller (verified order if order_id given, else direct seller rating)."""
    farmer = db.session.get(User, farmer_id)
    if not farmer or not farmer.is_farmer:
        raise LookupError("Farmer not found")
    if farmer.id == buyer.id:
        raise ValidationError("You cannot rate your own account", "farmer_id")

    if data.get("order_id"):
        order_id = int(data["order_id"])
        order = db.session.get(Order, order_id)
        if not order or order.farmer_id != farmer.id:
            raise LookupError("Order not found for this farmer")
        return create_order_review(order_id, buyer, data), True

    rating = _parse_rating_value(data.get("rating"))
    comment = clean_str(data.get("comment"), "comment", required=False, max_len=1000)

    existing = Review.query.filter_by(
        reviewer_id=buyer.id,
        reviewed_user_id=farmer.id,
        order_id=None,
    ).first()
    if existing:
        existing.rating = rating
        existing.comment = comment
        notify_user(
            farmer.id,
            "Buyer rating updated",
            f"{buyer.full_name} updated their rating for you to {rating}/5 stars.",
            "review",
        )
        db.session.commit()
        return existing, False

    review = Review(
        reviewer_id=buyer.id,
        reviewed_user_id=farmer.id,
        order_id=None,
        rating=rating,
        comment=comment,
    )
    db.session.add(review)
    notify_user(
        farmer.id,
        "New buyer rating received",
        f"{buyer.full_name} rated your farm {rating}/5 stars.",
        "review",
    )
    db.session.commit()
    return review, True
