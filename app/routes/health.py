from flask import Blueprint, jsonify

bp = Blueprint("health", __name__)


@bp.route("/")
def home():
    return "PlateShare is running."


@bp.route("/health")
def health():
    return jsonify(status="ok")
