"""Authentication, profile, and localization API routes."""
import random
from decimal import Decimal

from flask import Blueprint, jsonify, request, session
from flask_login import current_user, login_required, login_user, logout_user

from ..extensions import db
from ..models import BuyerProfile, FarmerProfile, Notification, User
from ..services.serialization import serialize_user
from ..utils.geo import KERALA_DISTRICTS, coords_for_district
from ..utils.i18n import TRANSLATIONS, get_current_language, get_dictionary
from ..utils.uploads import delete_uploaded_image, save_uploaded_image
from ..utils.validators import ValidationError, clean_str, parse_coord
from ._helpers import get_payload, handle_api_errors

auth_bp = Blueprint("auth", __name__)

BUYER_CURSOR_EMOJIS = [
    "🍅", "🥕", "🍌", "🍍", "🥥", "🍆", "🌽", "🌶️",
    "🥔", "🧅", "🥦", "🥬", "🍉", "🥭", "🍓", "🍋", "🫑", "🥒",
]


def _pick_buyer_cursor_emoji() -> str:
    prev = session.get("buyer_cursor_emoji")
    choices = [e for e in BUYER_CURSOR_EMOJIS if e != prev] or BUYER_CURSOR_EMOJIS
    chosen = random.choice(choices)
    session["buyer_cursor_emoji"] = chosen
    return chosen


@auth_bp.post("/api/auth/register")
@handle_api_errors
def register():
    data = get_payload()
    full_name = clean_str(data.get("full_name"), "full_name", required=True, max_len=120)
    email = clean_str(data.get("email"), "email", required=True, max_len=255).lower()
    phone = clean_str(data.get("phone"), "phone", required=True, max_len=20)
    password = data.get("password") or ""
    if len(password) < 6:
        raise ValidationError("Password must be at least 6 characters", "password")

    role = clean_str(data.get("role"), "role", required=True, max_len=10).lower()
    if role not in ("farmer", "buyer"):
        raise ValidationError("Role must be 'farmer' or 'buyer'", "role")

    district = clean_str(data.get("district"), "district", required=True, max_len=60)
    state = clean_str(data.get("state") or "Kerala", "state", required=True, max_len=60)
    location = clean_str(data.get("location") or f"{district}, {state}", "location", required=False, max_len=160)
    language = clean_str(data.get("language") or "en", "language", required=False, max_len=2).lower()
    if language not in TRANSLATIONS:
        language = "en"

    if User.query.filter_by(email=email).first():
        return jsonify(error="Email address is already registered"), 409
    if User.query.filter_by(phone=phone).first():
        return jsonify(error="Mobile number is already registered"), 409

    lat = parse_coord(data.get("latitude"), "latitude", True)
    lon = parse_coord(data.get("longitude"), "longitude", False)
    if lat is None or lon is None:
        dlat, dlon = coords_for_district(district)
        if dlat is not None and dlon is not None:
            lat = Decimal(str(dlat)).quantize(Decimal("0.000001"))
            lon = Decimal(str(dlon)).quantize(Decimal("0.000001"))

    profile_image_path = None
    if "profile_image" in request.files and request.files["profile_image"].filename:
        profile_image_path = save_uploaded_image(request.files["profile_image"], subdir="profiles")

    user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        role=role,
        district=district,
        state=state,
        location=location,
        latitude=lat,
        longitude=lon,
        profile_image=profile_image_path,
        language=language,
        is_active=True,
    )
    user.set_password(password)

    if role == "farmer":
        farm_name = clean_str(data.get("farm_name"), "farm_name", required=True, max_len=150)
        farm_address = clean_str(data.get("farm_address") or location, "farm_address", required=False, max_len=255)
        primary_crops = clean_str(data.get("primary_crops"), "primary_crops", required=False, max_len=255)
        user.farmer_profile = FarmerProfile(
            farm_name=farm_name,
            farm_address=farm_address,
            primary_crops=primary_crops,
        )
    else:
        business_name = clean_str(data.get("business_name"), "business_name", required=True, max_len=150)
        buyer_category = clean_str(data.get("buyer_category") or "Retailer", "buyer_category", required=True, max_len=60)
        delivery_address = clean_str(data.get("delivery_address") or location, "delivery_address", required=False, max_len=255)
        user.buyer_profile = BuyerProfile(
            business_name=business_name,
            buyer_category=buyer_category,
            delivery_address=delivery_address,
        )

    db.session.add(user)
    db.session.commit()
    login_user(user, remember=True)
    session["lang"] = user.language
    cursor_emoji = _pick_buyer_cursor_emoji() if user.is_buyer else None
    if not user.is_buyer:
        session.pop("buyer_cursor_emoji", None)
    return jsonify(
        user=serialize_user(user, include_private=True),
        cursor_emoji=cursor_emoji,
        message="Registration successful",
    ), 201


@auth_bp.post("/api/auth/login")
@handle_api_errors
def login():
    data = get_payload()
    email = clean_str(data.get("email"), "email", required=True, max_len=255).lower()
    password = data.get("password") or ""
    if not password:
        raise ValidationError("Password is required", "password")

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify(error="Invalid email or password"), 401
    if not user.is_active:
        return jsonify(error="Your account has been deactivated by an administrator"), 403

    login_user(user, remember=bool(data.get("remember", True)))
    session["lang"] = user.language
    cursor_emoji = _pick_buyer_cursor_emoji() if user.is_buyer else None
    if not user.is_buyer:
        session.pop("buyer_cursor_emoji", None)
    return jsonify(
        user=serialize_user(user, include_private=True),
        cursor_emoji=cursor_emoji,
        message="Login successful",
    )


@auth_bp.post("/api/auth/logout")
def logout():
    if current_user.is_authenticated:
        logout_user()
    session.pop("buyer_cursor_emoji", None)
    return jsonify(message="Logged out successfully")


@auth_bp.get("/api/auth/me")
def me():
    if not current_user.is_authenticated:
        return jsonify(authenticated=False, user=None, language=get_current_language()), 200
    unread = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    cursor_emoji = None
    if current_user.is_buyer:
        cursor_emoji = session.get("buyer_cursor_emoji") or _pick_buyer_cursor_emoji()
    return jsonify(
        authenticated=True,
        user=serialize_user(current_user, include_private=True),
        unread_notifications=unread,
        language=get_current_language(),
        cursor_emoji=cursor_emoji,
    )


@auth_bp.put("/api/auth/profile")
@login_required
@handle_api_errors
def update_profile():
    data = get_payload()
    if "full_name" in data:
        current_user.full_name = clean_str(data.get("full_name"), "full_name", required=True, max_len=120)
    if "phone" in data:
        phone = clean_str(data.get("phone"), "phone", required=True, max_len=20)
        dup = User.query.filter(User.phone == phone, User.id != current_user.id).first()
        if dup:
            return jsonify(error="Mobile number is already in use"), 409
        current_user.phone = phone
    if "district" in data:
        current_user.district = clean_str(data.get("district"), "district", required=True, max_len=60)
    if "state" in data:
        current_user.state = clean_str(data.get("state"), "state", required=True, max_len=60)
    if "location" in data:
        current_user.location = clean_str(data.get("location"), "location", required=False, max_len=160)
    if "latitude" in data:
        current_user.latitude = parse_coord(data.get("latitude"), "latitude", True)
    if "longitude" in data:
        current_user.longitude = parse_coord(data.get("longitude"), "longitude", False)
    if "language" in data and data.get("language") in TRANSLATIONS:
        current_user.language = data["language"]
        session["lang"] = data["language"]

    if "profile_image" in request.files and request.files["profile_image"].filename:
        old_img = current_user.profile_image
        current_user.profile_image = save_uploaded_image(request.files["profile_image"], subdir="profiles")
        delete_uploaded_image(old_img)

    if current_user.is_farmer and current_user.farmer_profile:
        fp = current_user.farmer_profile
        if "farm_name" in data:
            fp.farm_name = clean_str(data.get("farm_name"), "farm_name", required=True, max_len=150)
        if "farm_address" in data:
            fp.farm_address = clean_str(data.get("farm_address"), "farm_address", required=False, max_len=255)
        if "primary_crops" in data:
            fp.primary_crops = clean_str(data.get("primary_crops"), "primary_crops", required=False, max_len=255)

    if current_user.is_buyer and current_user.buyer_profile:
        bp = current_user.buyer_profile
        if "business_name" in data:
            bp.business_name = clean_str(data.get("business_name"), "business_name", required=True, max_len=150)
        if "buyer_category" in data:
            bp.buyer_category = clean_str(data.get("buyer_category"), "buyer_category", required=True, max_len=60)
        if "delivery_address" in data:
            bp.delivery_address = clean_str(data.get("delivery_address"), "delivery_address", required=False, max_len=255)

    if data.get("new_password"):
        current_pw = data.get("current_password") or ""
        if not current_user.check_password(current_pw):
            raise ValidationError("Current password is incorrect", "current_password")
        new_pw = data["new_password"]
        if len(new_pw) < 6:
            raise ValidationError("New password must be at least 6 characters", "new_password")
        current_user.set_password(new_pw)

    db.session.commit()
    return jsonify(user=serialize_user(current_user, include_private=True), message="Profile updated")


@auth_bp.put("/api/auth/language")
@handle_api_errors
def set_language():
    data = get_payload()
    lang = clean_str(data.get("language"), "language", required=True, max_len=2).lower()
    if lang not in TRANSLATIONS:
        raise ValidationError("Unsupported language; choose 'en' or 'ml'", "language")
    session["lang"] = lang
    if current_user.is_authenticated:
        current_user.language = lang
        db.session.commit()
    return jsonify(language=lang, translations=get_dictionary(lang))


@auth_bp.get("/api/i18n")
def i18n_dictionary():
    lang = request.args.get("lang") or get_current_language()
    if lang not in TRANSLATIONS:
        lang = "en"
    return jsonify(language=lang, translations=get_dictionary(lang), districts=list(KERALA_DISTRICTS.keys()))
