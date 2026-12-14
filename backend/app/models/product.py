from sqlalchemy import CheckConstraint

from ..extensions import db
from ._common import PRODUCT_STATUSES, QUALITY_GRADES, check_in, utcnow


class Product(db.Model):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_products_quantity_nonneg"),
        CheckConstraint("price_per_unit > 0", name="ck_products_price_pos"),
        CheckConstraint(check_in("status", PRODUCT_STATUSES), name="ck_products_status"),
        CheckConstraint(check_in("quality_grade", QUALITY_GRADES), name="ck_products_grade"),
        db.Index("ix_products_status_category", "status", "category"),
        db.Index("ix_products_name_price", "name", "price_per_unit"),
    )

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    name = db.Column(db.String(100), nullable=False, index=True)
    category = db.Column(db.String(60), nullable=False)
    variety = db.Column(db.String(100))
    description = db.Column(db.Text)
    quantity = db.Column(db.Numeric(12, 2), nullable=False)
    unit = db.Column(db.String(20), nullable=False, default="kg")
    price_per_unit = db.Column(db.Numeric(10, 2), nullable=False)
    quality_grade = db.Column(db.String(1), nullable=False, default="A")
    harvest_date = db.Column(db.Date)
    availability_date = db.Column(db.Date)
    latitude = db.Column(db.Numeric(9, 6))
    longitude = db.Column(db.Numeric(9, 6))
    pickup_location = db.Column(db.String(160))
    status = db.Column(db.String(12), nullable=False, default="available")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    farmer = db.relationship("User", foreign_keys=[farmer_id])
    images = db.relationship(
        "ProductImage", back_populates="product", cascade="all, delete-orphan",
        order_by="ProductImage.id",
    )


class ProductImage(db.Model):
    __tablename__ = "product_images"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    image_path = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    product = db.relationship("Product", back_populates="images")


class SavedProduct(db.Model):
    """Buyer's saved/bookmarked products (needed by the buyer dashboard)."""
    __tablename__ = "saved_products"
    __table_args__ = (db.UniqueConstraint("buyer_id", "product_id", name="uq_saved_buyer_product"),)

    id = db.Column(db.Integer, primary_key=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ProductReport(db.Model):
    """User reports of inappropriate listings (needed by the admin 'reported content' view)."""
    __tablename__ = "product_reports"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(12), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
