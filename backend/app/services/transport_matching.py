"""Shared transportation matching algorithm using Haversine distances, dates, and capacity."""
from flask import current_app

from ..models import TransportGroup, TransportRequest
from ..utils.geo import haversine_km


def _score_pair(
    pickup_km: float,
    dest_km: float,
    date_gap_days: int,
    combined_load: float,
    vehicle_capacity: float,
    max_pickup_km: float,
    max_dest_km: float,
    max_date_gap: int,
) -> tuple[int, list[str]]:
    dest_score = 45.0 * max(0.0, 1.0 - (dest_km / max(max_dest_km, 1.0)))
    pickup_score = 20.0 * max(0.0, 1.0 - (pickup_km / max(max_pickup_km, 1.0)))
    date_score = 25.0 * (1.0 - (date_gap_days / max(max_date_gap + 1, 1)))
    utilization = min(1.0, combined_load / max(vehicle_capacity, 1.0))
    load_score = 10.0 * utilization
    total = int(round(min(100.0, max(1.0, dest_score + pickup_score + date_score + load_score))))

    reasons = []
    if dest_km <= 2:
        reasons.append("Same destination area")
    else:
        reasons.append(f"Destinations within {dest_km:.1f} km")
    if date_gap_days == 0:
        reasons.append("Same pickup date")
    else:
        reasons.append(f"Pickup dates within {date_gap_days} day(s)")
    if pickup_km <= 5:
        reasons.append("Nearby pickup locations")
    else:
        reasons.append(f"Pickup points {pickup_km:.1f} km apart")
    reasons.append(
        f"Combined load {combined_load:.0f}/{vehicle_capacity:.0f} kg fits vehicle capacity"
    )
    return total, reasons


def find_matches_for_request(req: TransportRequest) -> dict:
    """Find compatible open transport requests and open transport groups for `req`."""
    max_pickup_km = float(current_app.config.get("MATCH_MAX_PICKUP_KM", 25))
    max_dest_km = float(current_app.config.get("MATCH_MAX_DEST_KM", 15))
    max_date_gap = int(current_app.config.get("MATCH_MAX_DATE_GAP_DAYS", 1))

    candidate_requests = (
        TransportRequest.query
        .filter(
            TransportRequest.id != req.id,
            TransportRequest.farmer_id != req.farmer_id,
            TransportRequest.status == "open",
        )
        .all()
    )

    matched_requests = []
    for other in candidate_requests:
        date_gap = abs((other.pickup_date - req.pickup_date).days)
        if date_gap > max_date_gap:
            continue
        dest_km = haversine_km(
            req.destination_latitude, req.destination_longitude,
            other.destination_latitude, other.destination_longitude,
        )
        if dest_km is None or dest_km > max_dest_km:
            continue
        pickup_km = haversine_km(
            req.pickup_latitude, req.pickup_longitude,
            other.pickup_latitude, other.pickup_longitude,
        )
        if pickup_km is None or pickup_km > max_pickup_km:
            continue

        cap = max(float(req.estimated_vehicle_capacity), float(other.estimated_vehicle_capacity))
        combined = float(req.quantity) + float(other.quantity)
        if combined > cap:
            continue

        score, reasons = _score_pair(
            pickup_km, dest_km, date_gap, combined, cap,
            max_pickup_km, max_dest_km, max_date_gap,
        )
        matched_requests.append({
            "match_type": "request",
            "request_id": other.id,
            "farmer_id": other.farmer_id,
            "farmer_name": other.farmer.full_name if other.farmer else None,
            "pickup_location": other.pickup_location,
            "destination": other.destination,
            "pickup_date": other.pickup_date.isoformat(),
            "product_type": other.product_type,
            "quantity": float(other.quantity),
            "unit": other.unit,
            "estimated_cost": float(other.estimated_cost),
            "pickup_distance_km": pickup_km,
            "destination_distance_km": dest_km,
            "compatibility_score": score,
            "summary": f"{score}% compatibility – Shared Trip to {other.destination}",
            "reasons": reasons,
        })

    matched_requests.sort(key=lambda m: m["compatibility_score"], reverse=True)

    open_groups = TransportGroup.query.filter(TransportGroup.status == "open").all()
    matched_groups = []
    for grp in open_groups:
        already_member = any(
            m.farmer_id == req.farmer_id and m.participation_status != "left"
            for m in grp.members
        )
        if already_member:
            continue
        date_gap = abs((grp.pickup_date - req.pickup_date).days)
        if date_gap > max_date_gap:
            continue
        dest_km = haversine_km(
            req.destination_latitude, req.destination_longitude,
            grp.destination_latitude, grp.destination_longitude,
        )
        if dest_km is None or dest_km > max_dest_km:
            continue
        combined = float(grp.total_load) + float(req.quantity)
        cap = float(grp.vehicle_capacity)
        if combined > cap:
            continue

        # Measure pickup distance against active group members (or creator)
        member_pickups = []
        for m in grp.members:
            if m.participation_status != "left" and m.transport_request:
                d = haversine_km(
                    req.pickup_latitude, req.pickup_longitude,
                    m.transport_request.pickup_latitude, m.transport_request.pickup_longitude,
                )
                if d is not None:
                    member_pickups.append(d)
        pickup_km = min(member_pickups) if member_pickups else 0.0
        if member_pickups and pickup_km > max_pickup_km:
            continue

        score, reasons = _score_pair(
            pickup_km, dest_km, date_gap, combined, cap,
            max_pickup_km, max_dest_km, max_date_gap,
        )
        matched_groups.append({
            "match_type": "group",
            "group_id": grp.id,
            "destination": grp.destination,
            "pickup_date": grp.pickup_date.isoformat(),
            "total_load": float(grp.total_load),
            "vehicle_capacity": cap,
            "remaining_capacity": round(cap - float(grp.total_load), 2),
            "estimated_total_cost": float(grp.estimated_total_cost),
            "pickup_distance_km": pickup_km,
            "destination_distance_km": dest_km,
            "compatibility_score": score,
            "summary": f"{score}% compatibility – Shared Trip to {grp.destination}",
            "reasons": reasons,
        })

    matched_groups.sort(key=lambda m: m["compatibility_score"], reverse=True)
    return {"requests": matched_requests, "groups": matched_groups}
