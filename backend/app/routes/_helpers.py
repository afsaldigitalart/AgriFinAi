"""Shared REST route helpers."""
from functools import wraps

from flask import jsonify, request

from ..services.order_service import ConflictError, PermissionDeniedError
from ..utils.validators import ValidationError


def get_payload() -> dict:
    """Return JSON body if JSON request, otherwise form data."""
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict()


def handle_api_errors(fn):
    """Map domain exceptions cleanly into consistent JSON HTTP responses."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ValidationError as exc:
            return jsonify(error=exc.message, field=exc.field), 400
        except PermissionDeniedError as exc:
            return jsonify(error=str(exc)), 403
        except LookupError as exc:
            return jsonify(error=str(exc)), 404
        except ConflictError as exc:
            return jsonify(error=str(exc)), 409
    return wrapper
