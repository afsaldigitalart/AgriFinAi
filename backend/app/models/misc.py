from sqlalchemy import CheckConstraint

from ..extensions import db
from ._common import utcnow


class Notification(db.Model):
    __tablename__ = "notifications"
    __table_args__ = (db.Index("ix_notif_user_read", "user_id", "is_read"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(40), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="notifications")


class PriceHistory(db.Model):
    """Historical market prices. `data_source` distinguishes demo data from real datasets."""
    __tablename__ = "price_history"
    __table_args__ = (
        CheckConstraint("recorded_price > 0", name="ck_price_pos"),
        db.UniqueConstraint("crop_name", "district", "market_name", "recorded_date", "data_source", name="uq_price_record"),
        db.Index("ix_price_crop_date", "crop_name", "recorded_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    crop_name = db.Column(db.String(100), nullable=False)
    district = db.Column(db.String(60), nullable=False)
    market_name = db.Column(db.String(120), nullable=False)
    recorded_price = db.Column(db.Numeric(10, 2), nullable=False)
    unit = db.Column(db.String(20), nullable=False, default="kg")
    recorded_date = db.Column(db.Date, nullable=False)
    data_source = db.Column(db.String(120), nullable=False)
