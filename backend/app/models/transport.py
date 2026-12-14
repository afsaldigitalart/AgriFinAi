from sqlalchemy import CheckConstraint

from ..extensions import db
from ._common import (
    PARTICIPATION_STATUSES, TRANSPORT_GROUP_STATUSES,
    TRANSPORT_REQUEST_STATUSES, check_in, utcnow,
)


class TransportRequest(db.Model):
    __tablename__ = "transport_requests"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_treq_qty_pos"),
        CheckConstraint("estimated_vehicle_capacity > 0", name="ck_treq_cap_pos"),
        CheckConstraint("estimated_cost >= 0", name="ck_treq_cost_nonneg"),
        CheckConstraint(check_in("status", TRANSPORT_REQUEST_STATUSES), name="ck_treq_status"),
        db.Index("ix_treq_status_date", "status", "pickup_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pickup_location = db.Column(db.String(160), nullable=False)
    pickup_latitude = db.Column(db.Numeric(9, 6), nullable=False)
    pickup_longitude = db.Column(db.Numeric(9, 6), nullable=False)
    destination = db.Column(db.String(160), nullable=False)
    destination_latitude = db.Column(db.Numeric(9, 6), nullable=False)
    destination_longitude = db.Column(db.Numeric(9, 6), nullable=False)
    pickup_date = db.Column(db.Date, nullable=False)
    product_type = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False)
    unit = db.Column(db.String(20), nullable=False, default="kg")
    estimated_vehicle_capacity = db.Column(db.Numeric(12, 2), nullable=False)
    estimated_cost = db.Column(db.Numeric(12, 2), nullable=False)  # an ESTIMATE, not a booking
    notes = db.Column(db.Text)
    status = db.Column(db.String(12), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    farmer = db.relationship("User")


class TransportGroup(db.Model):
    __tablename__ = "transport_groups"
    __table_args__ = (
        CheckConstraint("vehicle_capacity > 0", name="ck_tgroup_cap_pos"),
        CheckConstraint("total_load >= 0", name="ck_tgroup_load_nonneg"),
        CheckConstraint("total_load <= vehicle_capacity", name="ck_tgroup_load_le_cap"),
        CheckConstraint(check_in("status", TRANSPORT_GROUP_STATUSES), name="ck_tgroup_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    creator_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    destination = db.Column(db.String(160), nullable=False)
    destination_latitude = db.Column(db.Numeric(9, 6), nullable=False)
    destination_longitude = db.Column(db.Numeric(9, 6), nullable=False)
    pickup_date = db.Column(db.Date, nullable=False)
    vehicle_capacity = db.Column(db.Numeric(12, 2), nullable=False)
    total_load = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    estimated_total_cost = db.Column(db.Numeric(12, 2), nullable=False)  # an ESTIMATE
    status = db.Column(db.String(12), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    creator = db.relationship("User")
    members = db.relationship("TransportMember", back_populates="group", cascade="all, delete-orphan")


class TransportMember(db.Model):
    __tablename__ = "transport_members"
    __table_args__ = (
        CheckConstraint("allocated_load > 0", name="ck_tmember_load_pos"),
        CheckConstraint(check_in("participation_status", PARTICIPATION_STATUSES), name="ck_tmember_status"),
        db.UniqueConstraint("group_id", "farmer_id", name="uq_tmember_group_farmer"),
    )

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("transport_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    transport_request_id = db.Column(db.Integer, db.ForeignKey("transport_requests.id", ondelete="CASCADE"), nullable=False)
    allocated_load = db.Column(db.Numeric(12, 2), nullable=False)
    estimated_contribution = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    participation_status = db.Column(db.String(10), nullable=False, default="joined")

    group = db.relationship("TransportGroup", back_populates="members")
    farmer = db.relationship("User")
    transport_request = db.relationship("TransportRequest")
