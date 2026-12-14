"""Persistent in-app notifications REST API."""
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Notification
from ..services.serialization import serialize_notification
from ..utils.validators import parse_pagination

notifications_bp = Blueprint("notifications", __name__)


@notifications_bp.get("/api/notifications")
@login_required
def list_notifications():
    page, per_page = parse_pagination(request.args, default_per_page=20)
    unread_only = request.args.get("unread") == "true"

    query = Notification.query.filter_by(user_id=current_user.id)
    if unread_only:
        query = query.filter_by(is_read=False)

    pagination = query.order_by(Notification.created_at.desc(), Notification.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify(
        items=[serialize_notification(n) for n in pagination.items],
        unread_count=unread_count,
        total=pagination.total,
        page=pagination.page,
        pages=pagination.pages,
    )


@notifications_bp.put("/api/notifications/<int:notif_id>/read")
@login_required
def mark_read(notif_id: int):
    notif = Notification.query.filter_by(id=notif_id, user_id=current_user.id).first()
    if not notif:
        return jsonify(error="Notification not found"), 404
    notif.is_read = True
    db.session.commit()
    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify(notification=serialize_notification(notif), unread_count=unread_count)


@notifications_bp.put("/api/notifications/read-all")
@login_required
def mark_all_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify(unread_count=0, message="All notifications marked as read")
