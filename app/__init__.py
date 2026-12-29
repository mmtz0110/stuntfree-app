import hmac
import secrets

from flask import Flask, render_template, request, session
from flask_login import LoginManager, current_user
from werkzeug.exceptions import BadRequest

from app.config import Config

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FORM_FIELD = "csrf_token"


class InvalidCSRF(BadRequest):
    description = "Token CSRF tidak valid."


def generate_csrf_token() -> str:
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Silakan masuk untuk membuka halaman ini."
    login_manager.init_app(app)

    @app.context_processor
    def inject_csrf_token():
        return {"csrf_token": generate_csrf_token}

    @app.before_request
    def protect_against_csrf():
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None
        expected = session.get(CSRF_SESSION_KEY)
        submitted = request.form.get(CSRF_FORM_FIELD) or request.headers.get("X-CSRFToken")
        if not expected or not submitted or not submitted.isascii() or not hmac.compare_digest(expected, submitted):
            raise InvalidCSRF()
        return None

    @app.after_request
    def prevent_authenticated_page_caching(response):
        # Browsers can otherwise restore a logged-in page from their back/forward cache.
        if request.endpoint != "static" and (
            current_user.is_authenticated or request.endpoint == "auth.logout"
        ):
            response.headers["Cache-Control"] = "private, no-store, no-cache, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    from app.blueprints.auth.routes import auth_bp
    from app.blueprints.children.routes import children_bp
    from app.blueprints.dashboard.routes import dashboard_bp
    from app.models.user_model import UserModel
    from app.services.appwrite_service import AppwriteConfigurationError

    @app.errorhandler(AppwriteConfigurationError)
    def appwrite_unavailable(error):
        app.logger.error("%s", error)
        return render_template("appwrite_unavailable.html", detail=str(error) if app.debug else None), 503

    @login_manager.user_loader
    def load_user(user_id):
        return UserModel.get_login_user(user_id)

    app.register_blueprint(auth_bp)
    app.register_blueprint(children_bp)
    app.register_blueprint(dashboard_bp)

    @app.get("/health")
    def health():
        return {"status": "online", "message": "Stuntfree API is running"}

    return app
