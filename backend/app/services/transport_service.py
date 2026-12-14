"""Transactional shared transportation management & proportional cost allocation."""
from decimal import Decimal

from ..extensions import db
from ..models import TransportGroup, TransportMember, TransportRequest
from ..utils.geo import coords_for_district
from ..utils.validators import ValidationError, clean_str, parse_coord, parse_date, parse_decimal
from .cost_allocation import allocate_costs
from .notification_service import notify_user
from .order_service import ConflictError, PermissionDeniedError


def _lock_group(group_id: int) -> TransportGroup:
    query = db.session.query(TransportGroup).filter(TransportGroup.id == group_id)
    if db.engine.dialect.name != "sqlite":
        query = query.with_for_update()
    group = query.first()
    if not group:
        raise LookupError("Transport group not found")
    return group


def _reallocate_group(group: TransportGroup) -> None:
    """Recalculate group total_load and each active member's estimated contribution."""
    active = [m for m in group.members if m.participation_status != "left"]
    loads = {m.id: m.allocated_load for m in active}
    group.total_load = sum(loads.values(), Decimal("0.00"))
    shares = allocate_costs(group.estimated_total_cost, loads)
    for m in active:
        m.estimated_contribution = shares[m.id]


def _resolve_coords(lat_raw, lon_raw, place_name: str, fallback_lat=None, fallback_lon=None):
    lat = parse_coord(lat_raw, "latitude", True)
    lon = parse_coord(lon_raw, "longitude", False)
    if lat is not None and lon is not None:
        return lat, lon
    dlat, dlon = coords_for_district(place_name)
    if dlat is not None and dlon is not None:
        return Decimal(str(dlat)).quantize(Decimal("0.000001")), Decimal(str(dlon)).quantize(Decimal("0.000001"))
    if fallback_lat is not None and fallback_lon is not None:
        return fallback_lat, fallback_lon
    raise ValidationError(f"Coordinates could not be determined for '{place_name}'", "location")


def create_transport_request(farmer, data: dict) -> TransportRequest:
    pickup_location = clean_str(data.get("pickup_location"), "pickup_location", required=True, max_len=160)
    destination = clean_str(data.get("destination"), "destination", required=True, max_len=160)
    pickup_date = parse_date(data.get("pickup_date"), "pickup_date", required=True)
    product_type = clean_str(data.get("product_type"), "product_type", required=True, max_len=100)
    quantity = parse_decimal(data.get("quantity"), "quantity", required=True, positive=True)
    unit = clean_str(data.get("unit") or "kg", "unit", required=True, max_len=20)
    capacity = parse_decimal(
        data.get("estimated_vehicle_capacity"), "estimated_vehicle_capacity", required=True, positive=True
    )
    if quantity > capacity:
        raise ValidationError("Quantity cannot exceed estimated vehicle capacity", "quantity")
    estimated_cost = parse_decimal(data.get("estimated_cost"), "estimated_cost", required=True, non_negative=True)
    notes = clean_str(data.get("notes"), "notes", required=False, max_len=1000)

    p_lat, p_lon = _resolve_coords(
        data.get("pickup_latitude"), data.get("pickup_longitude"),
        pickup_location, farmer.latitude, farmer.longitude,
    )
    d_lat, d_lon = _resolve_coords(
        data.get("destination_latitude"), data.get("destination_longitude"),
        destination,
    )

    req = TransportRequest(
        farmer_id=farmer.id,
        pickup_location=pickup_location,
        pickup_latitude=p_lat,
        pickup_longitude=p_lon,
        destination=destination,
        destination_latitude=d_lat,
        destination_longitude=d_lon,
        pickup_date=pickup_date,
        product_type=product_type,
        quantity=quantity,
        unit=unit,
        estimated_vehicle_capacity=capacity,
        estimated_cost=estimated_cost,
        notes=notes,
        status="open",
    )
    db.session.add(req)
    db.session.commit()
    return req


def create_transport_group(farmer, data: dict) -> TransportGroup:
    req_id = data.get("transport_request_id")
    seed_req = None
    if req_id:
        seed_req = db.session.get(TransportRequest, int(req_id))
        if not seed_req:
            raise LookupError("Transport request not found")
        if seed_req.farmer_id != farmer.id:
            raise PermissionDeniedError("You can only create a group from your own transport request")
        if seed_req.status != "open":
            raise ConflictError("Transport request is already grouped or closed")

    destination = clean_str(
        data.get("destination") or (seed_req.destination if seed_req else None),
        "destination", required=True, max_len=160,
    )
    pickup_date = parse_date(
        data.get("pickup_date") or (seed_req.pickup_date if seed_req else None),
        "pickup_date", required=True,
    )
    capacity = parse_decimal(
        data.get("vehicle_capacity") or (seed_req.estimated_vehicle_capacity if seed_req else None),
        "vehicle_capacity", required=True, positive=True,
    )
    est_cost = parse_decimal(
        data.get("estimated_total_cost") or (seed_req.estimated_cost if seed_req else None),
        "estimated_total_cost", required=True, non_negative=True,
    )
    d_lat, d_lon = _resolve_coords(
        data.get("destination_latitude") or (seed_req.destination_latitude if seed_req else None),
        data.get("destination_longitude") or (seed_req.destination_longitude if seed_req else None),
        destination,
    )

    if seed_req and seed_req.quantity > capacity:
        raise ConflictError("Seed request load exceeds vehicle capacity")

    group = TransportGroup(
        creator_id=farmer.id,
        destination=destination,
        destination_latitude=d_lat,
        destination_longitude=d_lon,
        pickup_date=pickup_date,
        vehicle_capacity=capacity,
        total_load=Decimal("0.00"),
        estimated_total_cost=est_cost,
        status="open",
    )
    db.session.add(group)
    db.session.flush()

    if seed_req:
        member = TransportMember(
            group_id=group.id,
            farmer_id=farmer.id,
            transport_request_id=seed_req.id,
            allocated_load=seed_req.quantity,
            estimated_contribution=est_cost.quantize(Decimal("0.01")),
            participation_status="joined",
        )
        seed_req.status = "grouped"
        db.session.add(member)
        db.session.flush()
        _reallocate_group(group)

    db.session.commit()
    return group


def join_transport_group(group_id: int, farmer, transport_request_id: int) -> TransportGroup:
    if not transport_request_id:
        raise ValidationError("transport_request_id is required", "transport_request_id")

    group = _lock_group(group_id)
    if group.status != "open":
        raise ConflictError(f"Cannot join a transport group with status '{group.status}'")

    req = db.session.get(TransportRequest, int(transport_request_id))
    if not req:
        raise LookupError("Transport request not found")
    if req.farmer_id != farmer.id:
        raise PermissionDeniedError("You can only join using your own transport request")
    if req.status != "open":
        raise ConflictError("Transport request is not open")

    existing = TransportMember.query.filter_by(group_id=group.id, farmer_id=farmer.id).first()
    if existing and existing.participation_status != "left":
        raise ConflictError("You are already a member of this transport group")

    if group.total_load + req.quantity > group.vehicle_capacity:
        raise ConflictError(
            f"Adding {req.quantity} exceeds remaining capacity "
            f"({group.vehicle_capacity - group.total_load})"
        )

    if existing and existing.participation_status == "left":
        existing.transport_request_id = req.id
        existing.allocated_load = req.quantity
        existing.participation_status = "joined"
    else:
        db.session.add(TransportMember(
            group_id=group.id,
            farmer_id=farmer.id,
            transport_request_id=req.id,
            allocated_load=req.quantity,
            estimated_contribution=Decimal("0.00"),
            participation_status="joined",
        ))

    req.status = "grouped"
    db.session.flush()
    _reallocate_group(group)

    # Notify existing active members about the new participant
    for m in group.members:
        if m.farmer_id != farmer.id and m.participation_status != "left":
            notify_user(
                m.farmer_id,
                "Farmer joined transport group",
                f"{farmer.full_name} joined the shared trip to {group.destination}. Estimated costs updated.",
                "transport_group",
            )
    notify_user(
        farmer.id,
        "Joined shared transport group",
        f"You joined the shared trip to {group.destination}. Cost shares are estimates only.",
        "transport_group",
    )

    db.session.commit()
    return group


def leave_transport_group(group_id: int, farmer) -> TransportGroup:
    group = _lock_group(group_id)
    if group.status in ("confirmed", "closed", "cancelled"):
        raise ConflictError(f"Cannot leave a group that is already {group.status}")

    member = TransportMember.query.filter_by(group_id=group.id, farmer_id=farmer.id).first()
    if not member or member.participation_status == "left":
        raise LookupError("You are not an active member of this transport group")
    if member.participation_status == "confirmed":
        raise ConflictError("Cannot leave after confirming your participation")

    if member.transport_request:
        member.transport_request.status = "open"

    db.session.delete(member)
    db.session.flush()
    _reallocate_group(group)

    remaining_active = [m for m in group.members if m.participation_status != "left"]
    if not remaining_active:
        group.status = "cancelled"
    else:
        for m in remaining_active:
            notify_user(
                m.farmer_id,
                "Member left transport group",
                f"{farmer.full_name} left the shared trip to {group.destination}. Estimated contributions recalculated.",
                "transport_group",
            )

    db.session.commit()
    return group


def confirm_transport_participation(group_id: int, farmer) -> TransportGroup:
    group = _lock_group(group_id)
    if group.status not in ("open", "confirmed"):
        raise ConflictError(f"Cannot confirm participation for a {group.status} group")

    member = TransportMember.query.filter_by(group_id=group.id, farmer_id=farmer.id).first()
    if not member or member.participation_status == "left":
        raise LookupError("You are not an active member of this transport group")

    member.participation_status = "confirmed"
    active = [m for m in group.members if m.participation_status != "left"]
    if active and all(m.participation_status == "confirmed" for m in active):
        group.status = "confirmed"

    notify_user(
        group.creator_id,
        "Transport participation confirmed",
        f"{farmer.full_name} confirmed participation for the trip to {group.destination}.",
        "transport_confirmed",
    )
    db.session.commit()
    return group
