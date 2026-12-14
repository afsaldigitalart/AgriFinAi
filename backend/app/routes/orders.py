"""Purchase enquiries, order lifecycle, and reviews REST API."""
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Enquiry, Order
from ..services.order_service import (
    create_enquiry, create_order_review, create_or_update_seller_review,
    get_farmer_reviews_data, update_enquiry_status, update_order_status,
)
from ..services.serialization import serialize_enquiry, serialize_order, serialize_review
from ..utils.decorators import role_required
from ..utils.validators import ValidationError, parse_pagination
from ._helpers import get_payload, handle_api_errors

orders_bp = Blueprint("orders", __name__)


@orders_bp.post("/api/enquiries")
@role_required("buyer")
@handle_api_errors
def post_enquiry():
    enquiry = create_enquiry(current_user, get_payload())
    return jsonify(enquiry=serialize_enquiry(enquiry), message="Purchase enquiry submitted"), 201


@orders_bp.get("/api/enquiries")
@login_required
@handle_api_errors
def list_enquiries():
    page, per_page = parse_pagination(request.args, default_per_page=20)
    status = request.args.get("status")
    query = Enquiry.query
    if current_user.is_buyer:
        query = query.filter(Enquiry.buyer_id == current_user.id)
    elif current_user.is_farmer:
        query = query.filter(Enquiry.farmer_id == current_user.id)
    elif not current_user.is_admin:
        return jsonify(error="Forbidden"), 403

    if status:
        query = query.filter(Enquiry.status == status)

    pagination = query.order_by(Enquiry.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(
        items=[serialize_enquiry(e) for e in pagination.items],
        total=pagination.total,
        page=pagination.page,
        pages=pagination.pages,
    )


@orders_bp.put("/api/enquiries/<int:enquiry_id>/status")
@login_required
@handle_api_errors
def change_enquiry_status(enquiry_id: int):
    data = get_payload()
    new_status = (data.get("status") or "").strip().lower()
    if not new_status:
        raise ValidationError("status is required", "status")
    enquiry = update_enquiry_status(enquiry_id, current_user, new_status)
    return jsonify(
        enquiry=serialize_enquiry(enquiry),
        order=serialize_order(enquiry.order) if enquiry.order else None,
        message=f"Enquiry {new_status}",
    )


@orders_bp.get("/api/orders")
@login_required
@handle_api_errors
def list_orders():
    page, per_page = parse_pagination(request.args, default_per_page=20)
    status = request.args.get("status")
    query = Order.query
    if current_user.is_buyer:
        query = query.filter(Order.buyer_id == current_user.id)
    elif current_user.is_farmer:
        query = query.filter(Order.farmer_id == current_user.id)
    elif not current_user.is_admin:
        return jsonify(error="Forbidden"), 403

    if status:
        query = query.filter(Order.status == status)

    pagination = query.order_by(Order.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(
        items=[serialize_order(o) for o in pagination.items],
        total=pagination.total,
        page=pagination.page,
        pages=pagination.pages,
    )


@orders_bp.put("/api/orders/<int:order_id>/status")
@login_required
@handle_api_errors
def change_order_status(order_id: int):
    data = get_payload()
    new_status = (data.get("status") or "").strip().lower()
    if not new_status:
        raise ValidationError("status is required", "status")
    order = update_order_status(order_id, current_user, new_status)
    return jsonify(order=serialize_order(order), message=f"Order updated to {new_status}")


@orders_bp.post("/api/orders/<int:order_id>/review")
@role_required("buyer")
@handle_api_errors
def post_review(order_id: int):
    review = create_order_review(order_id, current_user, get_payload())
    return jsonify(review=serialize_review(review), message="Review submitted"), 201


@orders_bp.get("/api/farmers/<int:farmer_id>/reviews")
@handle_api_errors
def get_farmer_reviews(farmer_id: int):
    return jsonify(get_farmer_reviews_data(farmer_id))


@orders_bp.post("/api/farmers/<int:farmer_id>/reviews")
@role_required("buyer")
@handle_api_errors
def post_farmer_review(farmer_id: int):
    review, created = create_or_update_seller_review(farmer_id, current_user, get_payload())
    data = get_farmer_reviews_data(farmer_id)
    return jsonify(
        review=serialize_review(review),
        summary=data["summary"],
        message="Seller rating submitted" if created else "Seller rating updated",
    ), 201 if created else 200
