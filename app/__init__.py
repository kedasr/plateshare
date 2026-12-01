from flask import Flask

from .config import Config
from .extensions import csrf, db, login_manager


def create_app(config_object=None):
    """Application factory: builds and configures the Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_object or Config)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from .errors import register_error_handlers
    from .routes.auth import bp as auth_bp
    from .routes.health import bp as health_bp
    from .routes.households import bp as households_bp
    from .routes.main import bp as main_bp
    from .routes.mealplan import bp as mealplan_bp
    from .routes.profile import bp as profile_bp
    from .routes.recipes import bp as recipes_bp
    from .routes.shopping import bp as shopping_bp
    from .seed import seed_command, seed_database

    app.register_blueprint(health_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(households_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(recipes_bp)
    app.register_blueprint(mealplan_bp)
    app.register_blueprint(shopping_bp)
    register_error_handlers(app)
    app.cli.add_command(seed_command)

    with app.app_context():
        # Creates any missing tables. It does not change tables that already exist.
        db.create_all()
        if app.config.get("AUTO_SEED"):
            seed_database()

    return app
