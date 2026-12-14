"""Role-based access control decorators and user status checks."""
from functools import wraps

from flask import abort, jsonify, redirect, request, url_for
from flask_login import current_user, login_required


def _wants_json() -> bool:
    return (
        request.path.startswith("/api/")
        or request.accept_mimetypes.best == "application/json"
    )


def role_required(*roles: str):
    """Require an authenticated, active user whose role is in `roles`."""
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if not current_user.is_active:
                if _wants_json():
                    return jsonify(error="Account is deactivated"), 403
                abort(403)
            if current_user.role not in roles:
                if _wants_json():
                    return jsonify(error="Insufficient permissions for this action"), 403
                if current_user.is_farmer:
                    return redirect(url_for("pages.farmer_dashboard"))
                if current_user.is_buyer:
                    return redirect(url_for("pages.buyer_dashboard"))
                if current_user.is_admin:
                    return redirect(url_for("pages.admin_dashboard"))
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator
