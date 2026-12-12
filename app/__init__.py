from flask import Flask
from flask_cors import CORS
from app.branches.routes_health import health_bp
from app.branches.routes_push import push_bp
from app.branches.routes_chat import chat_bp
from app.branches.routes_media import media_bp
from app.branches.routes_guide import guide_bp


def create_app():
    app = Flask(__name__)
    CORS(app)

    # Register branch routes
    app.register_blueprint(health_bp)
    app.register_blueprint(push_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(media_bp)
    app.register_blueprint(guide_bp)

    return app
