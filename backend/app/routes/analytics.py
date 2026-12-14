"""Analytics, market intelligence, and ML price prediction API routes."""
from flask import Blueprint, jsonify, request
from flask_login import current_user

from ..ml.price_predictor import predict_crop_price
from ..services.analytics_service import (
    get_buyer_analytics, get_farmer_analytics, get_market_analytics,
)
from ..utils.decorators import role_required
from ..utils.validators import parse_date
from ._helpers import handle_api_errors

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.get("/api/analytics/farmer")
@role_required("farmer", "admin")
def farmer_analytics():
    return jsonify(get_farmer_analytics(current_user))


@analytics_bp.get("/api/analytics/buyer")
@role_required("buyer", "admin")
def buyer_analytics():
    return jsonify(get_buyer_analytics(current_user))


@analytics_bp.get("/api/analytics/market")
def market_analytics():
    crop = (request.args.get("crop") or "").strip() or None
    district = (request.args.get("district") or "").strip() or None
    return jsonify(get_market_analytics(crop_name=crop, district=district))


@analytics_bp.get("/api/analytics/predict")
@handle_api_errors
def predict_price():
    crop = (request.args.get("crop") or "Tomato").strip()
    district = (request.args.get("district") or "Ernakulam").strip()
    target_date = parse_date(request.args.get("target_date"), "target_date", required=False)
    return jsonify(predict_crop_price(crop, district, target_date))
