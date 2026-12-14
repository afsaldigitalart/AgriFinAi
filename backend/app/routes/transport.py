"""Shared transportation requests, matching, and group coordination API."""
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from ..extensions import db
from ..models import TransportGroup, TransportRequest
from ..services.serialization import serialize_transport_group, serialize_transport_request
from ..services.transport_matching import find_matches_for_request
from ..services.transport_service import (
    confirm_transport_participation, create_transport_group,
    create_transport_request, join_transport_group, leave_transport_group,
)
from ..utils.decorators import role_required
from ._helpers import get_payload, handle_api_errors

transport_bp = Blueprint("transport", __name__)


@transport_bp.post("/api/transport/requests")
@role_required("farmer")
@handle_api_errors
def post_transport_request():
    req = create_transport_request(current_user, get_payload())
    return jsonify(
        transport_request=serialize_transport_request(req),
        message="Transportation request created",
    ), 201


@transport_bp.get("/api/transport/requests")
@login_required
@handle_api_errors
def list_transport_requests():
    scope = request.args.get("scope", "all")
    status = request.args.get("status")
    query = TransportRequest.query
    if scope == "mine" and current_user.is_farmer:
        query = query.filter(TransportRequest.farmer_id == current_user.id)
    elif status:
        query = query.filter(TransportRequest.status == status)
    else:
        query = query.filter(TransportRequest.status.in_(("open", "grouped")))

    rows = query.order_by(TransportRequest.pickup_date.asc(), TransportRequest.id.desc()).all()
    return jsonify(items=[serialize_transport_request(r) for r in rows], total=len(rows))


@transport_bp.delete("/api/transport/requests/<int:req_id>")
@role_required("farmer", "admin")
@handle_api_errors
def cancel_transport_request(req_id: int):
    req = db.session.get(TransportRequest, req_id)
    if not req:
        raise LookupError("Transport request not found")
    if req.farmer_id != current_user.id and not current_user.is_admin:
        return jsonify(error="Forbidden"), 403
    if req.status != "open":
        return jsonify(error="Only open requests not in a group can be cancelled"), 409
    req.status = "cancelled"
    db.session.commit()
    return jsonify(message="Transport request cancelled")


@transport_bp.get("/api/transport/matches")
@role_required("farmer", "admin")
@handle_api_errors
def get_transport_matches():
    req_id = request.args.get("request_id")
    if req_id:
        treq = db.session.get(TransportRequest, int(req_id))
        if not treq:
            raise LookupError("Transport request not found")
        if treq.farmer_id != current_user.id and not current_user.is_admin:
            return jsonify(error="Forbidden"), 403
    else:
        treq = (
            TransportRequest.query
            .filter_by(farmer_id=current_user.id, status="open")
            .order_by(TransportRequest.pickup_date.asc())
            .first()
        )
        if not treq:
            return jsonify(request=None, requests=[], groups=[], message="No open transport requests found")

    matches = find_matches_for_request(treq)
    return jsonify(
        request=serialize_transport_request(treq),
        requests=matches["requests"],
        groups=matches["groups"],
        disclaimer="Matching scores and costs are coordination estimates only.",
    )


@transport_bp.get("/api/transport/groups")
@login_required
def list_transport_groups():
    status = request.args.get("status")
    query = TransportGroup.query
    if status:
        query = query.filter(TransportGroup.status == status)
    groups = query.order_by(TransportGroup.pickup_date.asc(), TransportGroup.id.desc()).all()
    return jsonify(items=[serialize_transport_group(g) for g in groups], total=len(groups))


@transport_bp.post("/api/transport/groups")
@role_required("farmer")
@handle_api_errors
def post_transport_group():
    group = create_transport_group(current_user, get_payload())
    return jsonify(group=serialize_transport_group(group), message="Shared transport group created"), 201


@transport_bp.get("/api/transport/groups/<int:group_id>")
@login_required
@handle_api_errors
def get_transport_group(group_id: int):
    group = db.session.get(TransportGroup, group_id)
    if not group:
        raise LookupError("Transport group not found")
    return jsonify(group=serialize_transport_group(group))


@transport_bp.post("/api/transport/groups/<int:group_id>/join")
@role_required("farmer")
@handle_api_errors
def post_join_group(group_id: int):
    data = get_payload()
    req_id = data.get("transport_request_id")
    group = join_transport_group(group_id, current_user, int(req_id) if req_id else 0)
    return jsonify(group=serialize_transport_group(group), message="Joined transport group")


@transport_bp.post("/api/transport/groups/<int:group_id>/leave")
@role_required("farmer")
@handle_api_errors
def post_leave_group(group_id: int):
    group = leave_transport_group(group_id, current_user)
    return jsonify(group=serialize_transport_group(group), message="Left transport group")


@transport_bp.post("/api/transport/groups/<int:group_id>/confirm")
@role_required("farmer")
@handle_api_errors
def post_confirm_group(group_id: int):
    group = confirm_transport_participation(group_id, current_user)
    return jsonify(group=serialize_transport_group(group), message="Participation confirmed")
