from flask import Flask

from .config import Config


def create_app(config_object=None):
    """Application factory: builds and configures the Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_object or Config)

    from .routes.health import bp as health_bp

    app.register_blueprint(health_bp)

    return app
