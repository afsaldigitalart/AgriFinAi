"""HTML page routes and secure uploaded-file serving."""
from flask import Blueprint, current_app, redirect, render_template, send_from_directory, url_for
from flask_login import current_user, login_required

from ..utils.decorators import role_required

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def index():
    return render_template("landing.html")


@pages_bp.get("/login")
def login_page():
    if current_user.is_authenticated:
        return redirect(_dashboard_url_for(current_user))
    return render_template("login.html")


@pages_bp.get("/register")
def register_page():
    if current_user.is_authenticated:
        return redirect(_dashboard_url_for(current_user))
    return render_template("register.html")


@pages_bp.get("/marketplace")
def marketplace_page():
    return render_template("marketplace.html")


@pages_bp.get("/products/<int:product_id>")
def product_detail_page(product_id: int):
    return render_template("product_detail.html", product_id=product_id)


@pages_bp.get("/price-insights")
def price_insights_page():
    return render_template("price_insights.html")


@pages_bp.get("/nearby-farmers")
def nearby_farmers_page():
    return render_template("nearby_farmers.html")


@pages_bp.get("/dashboard")
@login_required
def dashboard_redirect():
    return redirect(_dashboard_url_for(current_user))


@pages_bp.get("/farmer/dashboard")
@role_required("farmer")
def farmer_dashboard():
    return render_template("farmer_dashboard.html")


@pages_bp.get("/buyer/dashboard")
@role_required("buyer")
def buyer_dashboard():
    return render_template("buyer_dashboard.html")


@pages_bp.get("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    return render_template("admin_dashboard.html")


@pages_bp.get("/uploads/<path:filename>")
def uploaded_file(filename: str):
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename)


def _dashboard_url_for(user) -> str:
    if user.is_farmer:
        return url_for("pages.farmer_dashboard")
    if user.is_buyer:
        return url_for("pages.buyer_dashboard")
    return url_for("pages.admin_dashboard")
