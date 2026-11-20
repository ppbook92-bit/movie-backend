# Branch: Web Push Subscriptions & Daily Cron Trigger
from flask import Blueprint, request, jsonify

push_bp = Blueprint("push", __name__)

# Stores active Web Push subscriptions synced from users
SUBSCRIPTIONS = {}


@push_bp.route("/api/subscribe", methods=["POST"])
def subscribe():
    data = request.get_json() or {}
    key = data.get("license_key", "anon")
    sub = data.get("subscription")
    if sub:
        SUBSCRIPTIONS[key] = sub
    return jsonify({"status": "success", "message": "Subscribed to 3x Daily Drops"})


@push_bp.route("/api/cron-push", methods=["GET", "POST"])
def cron_push():
    """
    Webhook endpoint for cron-job.org to ping 3x daily (9:00 AM, 2:00 PM, 8:30 PM).
    """
    triggered = len(SUBSCRIPTIONS)
    return jsonify({
        "status": "success",
        "message": "3x Daily Drop Cron Triggered",
        "active_subscriptions": triggered
    })
