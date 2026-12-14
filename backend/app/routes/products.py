"""Product CRUD, image uploads, saved bookmarks, and listing reports API."""
from decimal import Decimal

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Enquiry, Product, ProductImage, ProductReport, SavedProduct
from ..models._common import PRODUCT_STATUSES, QUALITY_GRADES
from ..services.order_service import get_farmer_rating_stats
from ..services.serialization import serialize_product
from ..utils.decorators import role_required
from ..utils.geo import coords_for_district
from ..utils.uploads import delete_uploaded_image, save_uploaded_image
from ..utils.validators import (
    ValidationError, clean_str, parse_coord, parse_date, parse_decimal,
    parse_pagination,
)
from ._helpers import get_payload, handle_api_errors

products_bp = Blueprint("products", __name__)


def _check_product_owner(product: Product) -> None:
    if product.farmer_id != current_user.id and not current_user.is_admin:
        raise PermissionError("You do not have permission to modify this product")


@products_bp.get("/api/products")
@login_required
@handle_api_errors
def list_my_products():
    page, per_page = parse_pagination(request.args)
    status_filter = request.args.get("status")
    query = Product.query.filter(Product.status != "removed")
    if current_user.is_farmer:
        query = query.filter(Product.farmer_id == current_user.id)
    elif not current_user.is_admin:
        query = query.filter(Product.status == "available")
    if status_filter and status_filter in PRODUCT_STATUSES:
        query = query.filter(Product.status == status_filter)

    pagination = query.order_by(Product.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(
        items=[serialize_product(p) for p in pagination.items],
        total=pagination.total,
        page=pagination.page,
        pages=pagination.pages,
        per_page=pagination.per_page,
    )


@products_bp.post("/api/products")
@role_required("farmer", "admin")
@handle_api_errors
def create_product():
    data = get_payload()
    name = clean_str(data.get("name"), "name", required=True, max_len=100)
    category = clean_str(data.get("category"), "category", required=True, max_len=60)
    variety = clean_str(data.get("variety"), "variety", required=False, max_len=100)
    description = clean_str(data.get("description"), "description", required=False, max_len=2000)
    quantity = parse_decimal(data.get("quantity"), "quantity", required=True, positive=True)
    unit = clean_str(data.get("unit") or "kg", "unit", required=True, max_len=20)
    price = parse_decimal(data.get("price_per_unit"), "price_per_unit", required=True, positive=True)
    grade = clean_str(data.get("quality_grade") or "A", "quality_grade", required=True, max_len=1).upper()
    if grade not in QUALITY_GRADES:
        raise ValidationError("quality_grade must be A, B, or C", "quality_grade")

    harvest_date = parse_date(data.get("harvest_date"), "harvest_date", required=False)
    availability_date = parse_date(data.get("availability_date"), "availability_date", required=False)
    pickup_location = clean_str(
        data.get("pickup_location") or f"{current_user.district}, Kerala",
        "pickup_location", required=False, max_len=160,
    )
    lat = parse_coord(data.get("latitude"), "latitude", True) or current_user.latitude
    lon = parse_coord(data.get("longitude"), "longitude", False) or current_user.longitude
    if lat is None or lon is None:
        dlat, dlon = coords_for_district(current_user.district)
        if dlat is not None and dlon is not None:
            lat = Decimal(str(dlat)).quantize(Decimal("0.000001"))
            lon = Decimal(str(dlon)).quantize(Decimal("0.000001"))

    product = Product(
        farmer_id=current_user.id,
        name=name,
        category=category,
        variety=variety,
        description=description,
        quantity=quantity,
        unit=unit,
        price_per_unit=price,
        quality_grade=grade,
        harvest_date=harvest_date,
        availability_date=availability_date,
        latitude=lat,
        longitude=lon,
        pickup_location=pickup_location,
        status="available",
    )
    db.session.add(product)
    db.session.flush()

    files = request.files.getlist("images")
    if not files and "image" in request.files:
        files = [request.files["image"]]
    for f in files:
        if f and f.filename:
            rel_path = save_uploaded_image(f, subdir="products")
            db.session.add(ProductImage(product_id=product.id, image_path=rel_path))

    db.session.commit()
    return jsonify(product=serialize_product(product), message="Product created"), 201


@products_bp.get("/api/products/saved")
@role_required("buyer")
def list_saved_products():
    saved = SavedProduct.query.filter_by(buyer_id=current_user.id).order_by(SavedProduct.created_at.desc()).all()
    prods = []
    for s in saved:
        prod = db.session.get(Product, s.product_id)
        if prod and prod.status != "removed":
            prods.append(prod)
    ratings = get_farmer_rating_stats([p.farmer_id for p in prods])
    items = [
        serialize_product(
            prod,
            current_user.latitude,
            current_user.longitude,
            is_saved=True,
            farmer_rating=ratings.get(prod.farmer_id),
        )
        for prod in prods
    ]
    return jsonify(items=items, total=len(items))


@products_bp.get("/api/products/<int:product_id>")
@handle_api_errors
def get_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product or (product.status == "removed" and not (current_user.is_authenticated and current_user.is_admin)):
        raise LookupError("Product not found")
    is_saved = False
    ref_lat = ref_lon = None
    if current_user.is_authenticated:
        ref_lat, ref_lon = current_user.latitude, current_user.longitude
        is_saved = SavedProduct.query.filter_by(buyer_id=current_user.id, product_id=product.id).first() is not None
    ratings = get_farmer_rating_stats([product.farmer_id])
    return jsonify(
        product=serialize_product(
            product,
            ref_lat,
            ref_lon,
            is_saved=is_saved,
            farmer_rating=ratings.get(product.farmer_id),
        )
    )


@products_bp.put("/api/products/<int:product_id>")
@role_required("farmer", "admin")
@handle_api_errors
def update_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product or product.status == "removed":
        raise LookupError("Product not found")
    try:
        _check_product_owner(product)
    except PermissionError as exc:
        return jsonify(error=str(exc)), 403

    data = get_payload()
    if "name" in data:
        product.name = clean_str(data.get("name"), "name", required=True, max_len=100)
    if "category" in data:
        product.category = clean_str(data.get("category"), "category", required=True, max_len=60)
    if "variety" in data:
        product.variety = clean_str(data.get("variety"), "variety", required=False, max_len=100)
    if "description" in data:
        product.description = clean_str(data.get("description"), "description", required=False, max_len=2000)
    if "unit" in data:
        product.unit = clean_str(data.get("unit"), "unit", required=True, max_len=20)
    if "price_per_unit" in data:
        product.price_per_unit = parse_decimal(data.get("price_per_unit"), "price_per_unit", required=True, positive=True)
    if "quantity" in data:
        qty = parse_decimal(data.get("quantity"), "quantity", required=True, non_negative=True)
        product.quantity = qty
        if qty == 0:
            product.status = "sold_out"
        elif product.status == "sold_out" and qty > 0:
            product.status = "available"
    if "quality_grade" in data:
        grade = clean_str(data.get("quality_grade"), "quality_grade", required=True, max_len=1).upper()
        if grade not in QUALITY_GRADES:
            raise ValidationError("quality_grade must be A, B, or C", "quality_grade")
        product.quality_grade = grade
    if "harvest_date" in data:
        product.harvest_date = parse_date(data.get("harvest_date"), "harvest_date", required=False)
    if "availability_date" in data:
        product.availability_date = parse_date(data.get("availability_date"), "availability_date", required=False)
    if "pickup_location" in data:
        product.pickup_location = clean_str(data.get("pickup_location"), "pickup_location", required=False, max_len=160)
    if "latitude" in data:
        product.latitude = parse_coord(data.get("latitude"), "latitude", True)
    if "longitude" in data:
        product.longitude = parse_coord(data.get("longitude"), "longitude", False)
    if "status" in data:
        new_status = clean_str(data.get("status"), "status", required=True, max_len=12)
        if new_status not in ("available", "sold_out", "inactive"):
            raise ValidationError("Invalid product status", "status")
        if new_status == "available" and product.quantity <= 0:
            raise ValidationError("Cannot set available when quantity is zero", "status")
        product.status = new_status

    for f in request.files.getlist("images"):
        if f and f.filename:
            rel_path = save_uploaded_image(f, subdir="products")
            db.session.add(ProductImage(product_id=product.id, image_path=rel_path))

    db.session.commit()
    return jsonify(product=serialize_product(product), message="Product updated")


@products_bp.delete("/api/products/<int:product_id>")
@role_required("farmer", "admin")
@handle_api_errors
def delete_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product or product.status == "removed":
        raise LookupError("Product not found")
    try:
        _check_product_owner(product)
    except PermissionError as exc:
        return jsonify(error=str(exc)), 403

    has_enquiries = Enquiry.query.filter_by(product_id=product.id).count() > 0
    if has_enquiries:
        product.status = "removed"
        db.session.commit()
        return jsonify(message="Product archived from marketplace (order history preserved)")

    for img in product.images:
        delete_uploaded_image(img.image_path)
    db.session.delete(product)
    db.session.commit()
    return jsonify(message="Product deleted")


@products_bp.post("/api/products/<int:product_id>/images")
@role_required("farmer", "admin")
@handle_api_errors
def upload_product_images(product_id: int):
    product = db.session.get(Product, product_id)
    if not product or product.status == "removed":
        raise LookupError("Product not found")
    try:
        _check_product_owner(product)
    except PermissionError as exc:
        return jsonify(error=str(exc)), 403

    files = request.files.getlist("images") or ([request.files["image"]] if "image" in request.files else [])
    if not files or not any(f and f.filename for f in files):
        raise ValidationError("Please select at least one image to upload", "images")

    added = []
    for f in files:
        if f and f.filename:
            rel_path = save_uploaded_image(f, subdir="products")
            img = ProductImage(product_id=product.id, image_path=rel_path)
            db.session.add(img)
            added.append(img)
    db.session.commit()
    return jsonify(product=serialize_product(product), added_count=len(added)), 201


@products_bp.delete("/api/products/<int:product_id>/images/<int:image_id>")
@role_required("farmer", "admin")
@handle_api_errors
def delete_product_image(product_id: int, image_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        raise LookupError("Product not found")
    try:
        _check_product_owner(product)
    except PermissionError as exc:
        return jsonify(error=str(exc)), 403

    img = ProductImage.query.filter_by(id=image_id, product_id=product.id).first()
    if not img:
        raise LookupError("Image not found")
    delete_uploaded_image(img.image_path)
    db.session.delete(img)
    db.session.commit()
    return jsonify(message="Image removed")


@products_bp.post("/api/products/<int:product_id>/save")
@role_required("buyer")
@handle_api_errors
def save_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product or product.status == "removed":
        raise LookupError("Product not found")
    existing = SavedProduct.query.filter_by(buyer_id=current_user.id, product_id=product.id).first()
    if not existing:
        db.session.add(SavedProduct(buyer_id=current_user.id, product_id=product.id))
        db.session.commit()
    return jsonify(saved=True, product_id=product.id)


@products_bp.delete("/api/products/<int:product_id>/save")
@role_required("buyer")
def unsave_product(product_id: int):
    existing = SavedProduct.query.filter_by(buyer_id=current_user.id, product_id=product_id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
    return jsonify(saved=False, product_id=product_id)


@products_bp.post("/api/products/<int:product_id>/report")
@login_required
@handle_api_errors
def report_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product or product.status == "removed":
        raise LookupError("Product not found")
    data = get_payload()
    reason = clean_str(data.get("reason"), "reason", required=True, max_len=255)
    report = ProductReport(product_id=product.id, reporter_id=current_user.id, reason=reason, status="open")
    db.session.add(report)
    db.session.commit()
    return jsonify(message="Listing reported to platform administrators", report_id=report.id), 201
