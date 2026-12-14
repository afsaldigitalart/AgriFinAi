from sqlalchemy import CheckConstraint

from ..extensions import db
from ._common import ENQUIRY_STATUSES, ORDER_STATUSES, check_in, utcnow


class Enquiry(db.Model):
    __tablename__ = "enquiries"
    __table_args__ = (
        CheckConstraint("requested_quantity > 0", name="ck_enquiries_qty_pos"),
        CheckConstraint(check_in("status", ENQUIRY_STATUSES), name="ck_enquiries_status"),
        db.Index("ix_enquiries_farmer_status", "farmer_id", "status"),
        db.Index("ix_enquiries_buyer_status", "buyer_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_quantity = db.Column(db.Numeric(12, 2), nullable=False)
    message = db.Column(db.Text)
    preferred_date = db.Column(db.Date)
    status = db.Column(db.String(12), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    buyer = db.relationship("User", foreign_keys=[buyer_id])
    farmer = db.relationship("User", foreign_keys=[farmer_id])
    product = db.relationship("Product")
    order = db.relationship("Order", back_populates="enquiry", uselist=False)


class Order(db.Model):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("total_quantity > 0", name="ck_orders_qty_pos"),
        CheckConstraint("agreed_price > 0", name="ck_orders_price_pos"),
        CheckConstraint(check_in("status", ORDER_STATUSES), name="ck_orders_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    enquiry_id = db.Column(db.Integer, db.ForeignKey("enquiries.id", ondelete="CASCADE"), nullable=False, unique=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    total_quantity = db.Column(db.Numeric(12, 2), nullable=False)
    agreed_price = db.Column(db.Numeric(10, 2), nullable=False)
    total_amount = db.Column(db.Numeric(14, 2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="accepted")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    enquiry = db.relationship("Enquiry", back_populates="order")
    buyer = db.relationship("User", foreign_keys=[buyer_id])
    farmer = db.relationship("User", foreign_keys=[farmer_id])
    review = db.relationship("Review", back_populates="order", uselist=False, cascade="all, delete-orphan")


class Review(db.Model):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
        db.UniqueConstraint("reviewer_id", "order_id", name="uq_review_reviewer_order"),
    )

    id = db.Column(db.Integer, primary_key=True)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reviewed_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=True)
    rating = db.Column(db.SmallInteger, nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    reviewer = db.relationship("User", foreign_keys=[reviewer_id])
    reviewed_user = db.relationship("User", foreign_keys=[reviewed_user_id])
    order = db.relationship("Order", back_populates="review")
