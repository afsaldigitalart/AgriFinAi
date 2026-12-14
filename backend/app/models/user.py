from flask_login import UserMixin
from sqlalchemy import CheckConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ._common import ROLES, check_in, utcnow


class User(UserMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(check_in("role", ROLES), name="ck_users_role"),
        db.Index("ix_users_role_district", "role", "district"),
    )

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    phone = db.Column(db.String(20), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    district = db.Column(db.String(60), nullable=False)
    state = db.Column(db.String(60), nullable=False, default="Kerala")
    location = db.Column(db.String(160))
    latitude = db.Column(db.Numeric(9, 6))
    longitude = db.Column(db.Numeric(9, 6))
    profile_image = db.Column(db.String(255))
    language = db.Column(db.String(2), nullable=False, default="en")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    farmer_profile = db.relationship(
        "FarmerProfile", back_populates="user", uselist=False,
        cascade="all, delete-orphan",
    )
    buyer_profile = db.relationship(
        "BuyerProfile", back_populates="user", uselist=False,
        cascade="all, delete-orphan",
    )
    notifications = db.relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_farmer(self) -> bool:
        return self.role == "farmer"

    @property
    def is_buyer(self) -> bool:
        return self.role == "buyer"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class FarmerProfile(db.Model):
    __tablename__ = "farmer_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    farm_name = db.Column(db.String(150), nullable=False)
    farm_address = db.Column(db.String(255))
    primary_crops = db.Column(db.String(255))

    user = db.relationship("User", back_populates="farmer_profile")


class BuyerProfile(db.Model):
    __tablename__ = "buyer_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    business_name = db.Column(db.String(150), nullable=False)
    buyer_category = db.Column(db.String(60), nullable=False)
    delivery_address = db.Column(db.String(255))

    user = db.relationship("User", back_populates="buyer_profile")
