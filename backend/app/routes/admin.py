"""Administrator management & platform oversight API routes."""
from flask import Blueprint, jsonify, request
from flask_login import current_user
from sqlalchemy import func

from ..extensions import db
from ..models import (
    Enquiry, Order, Product, ProductReport, TransportGroup, TransportRequest,
    User,
)
from ..services.serialization import (
    serialize_enquiry, serialize_product, serialize_transport_group,
    serialize_user,
)
from ..utils.decorators import role_required
from ..utils.validators import ValidationError, parse_pagination
from ._helpers import get_payload, handle_api_errors

admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/api/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    total_users = User.query.count()
    total_farmers = User.query.filter_by(role="farmer").count()
    total_buyers = User.query.filter_by(role="buyer").count()
    total_products = Product.query.filter(Product.status != "removed").count()
    active_listings = Product.query.filter_by(status="available").count()
    total_enquiries = Enquiry.query.count()
    completed_orders = Order.query.filter_by(status="completed").count()
    total_orders = Order.query.count()
    active_transport_groups = TransportGroup.query.filter(
        TransportGroup.status.in_(("open", "confirmed"))
    ).count()
    open_reports = ProductReport.query.filter_by(status="open").count()

    users_by_district = [
        {"district": r[0], "count": int(r[1])}
        for r in db.session.query(User.district, func.count(User.id))
        .group_by(User.district)
        .order_by(func.count(User.id).desc())
        .all()
    ]
    products_by_category = [
        {"category": r[0], "count": int(r[1])}
        for r in db.session.query(Product.category, func.count(Product.id))
        .filter(Product.status != "removed")
        .group_by(Product.category)
        .order_by(func.count(Product.id).desc())
        .all()
    ]

    return jsonify(
        stats={
            "total_users": total_users,
            "total_farmers": total_farmers,
            "total_buyers": total_buyers,
            "total_products": total_products,
            "active_listings": active_listings,
            "total_enquiries": total_enquiries,
            "total_orders": total_orders,
            "completed_orders": completed_orders,
            "active_transport_groups": active_transport_groups,
            "open_reports": open_reports,
        },
        analytics={
            "users_by_district": users_by_district,
            "products_by_category": products_by_category,
            "total_transport_requests": TransportRequest.query.count(),
        },
    )


@admin_bp.get("/api/admin/users")
@role_required("admin")
def admin_users():
    page, per_page = parse_pagination(request.args, default_per_page=25)
    role = request.args.get("role")
    q = (request.args.get("q") or "").strip()

    query = User.query
    if role in ("farmer", "buyer", "admin"):
        query = query.filter(User.role == role)
    if q:
        pat = f"%{q}%"
        query = query.filter((User.full_name.ilike(pat)) | (User.email.ilike(pat)) | (User.district.ilike(pat)))

    pagination = query.order_by(User.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(
        items=[serialize_user(u, include_private=True) for u in pagination.items],
        total=pagination.total,
        page=pagination.page,
        pages=pagination.pages,
    )


@admin_bp.put("/api/admin/users/<int:user_id>/status")
@role_required("admin")
@handle_api_errors
def toggle_user_status(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        raise LookupError("User not found")
    if user.id == current_user.id:
        raise ValidationError("You cannot deactivate your own admin account", "is_active")

    data = get_payload()
    if "is_active" in data:
        val = data["is_active"]
        if isinstance(val, str):
            user.is_active = val.lower() == "true"
        else:
            user.is_active = bool(val)
    else:
        user.is_active = not user.is_active

    db.session.commit()
    return jsonify(user=serialize_user(user, include_private=True), message="User status updated")


@admin_bp.get("/api/admin/products")
@role_required("admin")
def admin_products():
    page, per_page = parse_pagination(request.args, default_per_page=25)
    status = request.args.get("status")
    query = Product.query
    if status:
        query = query.filter(Product.status == status)
    else:
        query = query.filter(Product.status != "removed")
    pagination = query.order_by(Product.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(
        items=[serialize_product(p) for p in pagination.items],
        total=pagination.total,
        page=pagination.page,
        pages=pagination.pages,
    )


@admin_bp.delete("/api/admin/products/<int:product_id>")
@role_required("admin")
@handle_api_errors
def admin_remove_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        raise LookupError("Product not found")
    product.status = "removed"
    ProductReport.query.filter_by(product_id=product.id, status="open").update({"status": "resolved"})
    db.session.commit()
    return jsonify(message="Listing removed by administrator")


@admin_bp.get("/api/admin/enquiries")
@role_required("admin")
def admin_enquiries():
    page, per_page = parse_pagination(request.args, default_per_page=25)
    pagination = Enquiry.query.order_by(Enquiry.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(
        items=[serialize_enquiry(e) for e in pagination.items],
        total=pagination.total,
        page=pagination.page,
        pages=pagination.pages,
    )


@admin_bp.get("/api/admin/transport-groups")
@role_required("admin")
def admin_transport_groups():
    groups = TransportGroup.query.order_by(TransportGroup.created_at.desc()).all()
    return jsonify(items=[serialize_transport_group(g) for g in groups], total=len(groups))


@admin_bp.get("/api/admin/reports")
@role_required("admin")
def admin_reports():
    reports = ProductReport.query.order_by(ProductReport.created_at.desc()).all()
    items = []
    for r in reports:
        prod = db.session.get(Product, r.product_id)
        rep = db.session.get(User, r.reporter_id)
        items.append({
            "id": r.id,
            "product_id": r.product_id,
            "product_name": prod.name if prod else None,
            "product_status": prod.status if prod else None,
            "farmer_name": prod.farmer.full_name if prod and prod.farmer else None,
            "reporter_name": rep.full_name if rep else None,
            "reason": r.reason,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        })
    return jsonify(items=items, total=len(items))


@admin_bp.put("/api/admin/reports/<int:report_id>")
@role_required("admin")
@handle_api_errors
def admin_update_report(report_id: int):
    report = db.session.get(ProductReport, report_id)
    if not report:
        raise LookupError("Report not found")
    data = get_payload()
    status = (data.get("status") or "").strip().lower()
    if status not in ("open", "resolved", "dismissed"):
        raise ValidationError("Invalid report status", "status")
    report.status = status
    if status == "resolved" and data.get("remove_product"):
        prod = db.session.get(Product, report.product_id)
        if prod:
            prod.status = "removed"
    db.session.commit()
    return jsonify(message="Report updated", status=report.status)
