from .admin import admin_bp
from .analytics import analytics_bp
from .auth import auth_bp
from .marketplace import marketplace_bp
from .notifications import notifications_bp
from .orders import orders_bp
from .pages import pages_bp
from .products import products_bp
from .transport import transport_bp

ALL_BLUEPRINTS = [
    pages_bp,
    auth_bp,
    products_bp,
    marketplace_bp,
    orders_bp,
    notifications_bp,
    transport_bp,
    analytics_bp,
    admin_bp,
]
