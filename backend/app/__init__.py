import os

from flask import Flask, jsonify, redirect, request, session, url_for
from flask_login import current_user

from config import CONFIG_MAP
from .extensions import csrf, db, login_manager, migrate
from .routes import ALL_BLUEPRINTS
from .routes.auth import _pick_buyer_cursor_emoji
from .utils.geo import KERALA_DISTRICTS
from .utils.i18n import get_current_language, get_dictionary, t


def create_app(config_name: str | None = None) -> Flask:
    config_name = config_name or os.getenv("FLASK_ENV", "development")
    app = Flask(
        __name__,
        template_folder="../../frontend/templates",
        static_folder="../../frontend/static",
    )
    app.config.from_object(CONFIG_MAP.get(config_name, CONFIG_MAP["development"]))
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    from . import models  # noqa: F401  (registers tables with SQLAlchemy metadata)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(models.User, int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json":
            return jsonify(error="Authentication required"), 401
        return redirect(url_for("pages.login_page", next=request.path))

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    @app.context_processor
    def inject_globals():
        lang = get_current_language()
        cursor_emoji = None
        if current_user.is_authenticated and current_user.is_buyer:
            cursor_emoji = session.get("buyer_cursor_emoji") or _pick_buyer_cursor_emoji()
        return {
            "t": lambda key: t(key, lang),
            "active_lang": lang,
            "i18n_dict": get_dictionary(lang),
            "kerala_districts": list(KERALA_DISTRICTS.keys()),
            "buyer_cursor_emoji": cursor_emoji,
        }

    @app.get("/api/health")
    def health():
        db.session.execute(db.text("SELECT 1"))
        return jsonify(status="ok", database="connected")

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/api/"):
            return jsonify(error="Endpoint or resource not found"), 404
        return err

    @app.errorhandler(413)
    def payload_too_large(_err):
        return jsonify(error="Uploaded file size exceeds allowed limit"), 413

    return app
