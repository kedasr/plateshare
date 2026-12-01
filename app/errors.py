from flask import render_template
from flask_wtf.csrf import CSRFError

from .extensions import db


def _page(title, message, status):
    return render_template("error.html", title=title, message=message), status


def register_error_handlers(app):
    @app.errorhandler(CSRFError)
    def csrf_error(error):
        return _page(
            "Form expired",
            "Your form expired or was out of date. Refresh the page and try again.",
            400,
        )

    @app.errorhandler(400)
    def bad_request(error):
        return _page(
            "Something was wrong with that request",
            "Go back, check what you entered, and try again.",
            400,
        )

    @app.errorhandler(404)
    def not_found(error):
        return _page(
            "Page not found",
            "We could not find that page. The link may be wrong, or it may belong to another household.",
            404,
        )

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        try:
            return _page(
                "Something went wrong",
                "That was our mistake. Try again in a moment.",
                500,
            )
        except Exception:
            return "Something went wrong on our end.", 500
