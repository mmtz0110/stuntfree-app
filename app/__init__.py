from flask import Flask
from flask_login import LoginManager

from app.config import Config


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.init_app(app)

    from app.blueprints.auth.routes import auth_bp
    from app.blueprints.children.routes import children_bp
    from app.blueprints.dashboard.routes import dashboard_bp
    from app.models.user_model import UserModel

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
