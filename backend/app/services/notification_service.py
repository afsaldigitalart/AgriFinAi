"""Notification creation helper."""
from ..extensions import db
from ..models import Notification


def notify_user(user_id: int, title: str, message: str, notification_type: str) -> Notification:
    """Queue a persistent in-app notification in the current DB transaction."""
    notif = Notification(
        user_id=user_id,
        title=title[:160],
        message=message,
        notification_type=notification_type[:40],
        is_read=False,
    )
    db.session.add(notif)
    return notif
