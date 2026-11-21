# Branch: Health Check Route
from flask import Blueprint, jsonify

health_bp = Blueprint("health", __name__)


@health_bp.route("/", methods=["GET"])
def home():
    return jsonify({"status": "online", "message": "ChilliPick v7.3 Final Engine is live!"})
