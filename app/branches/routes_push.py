# Branch: Web Push Subscriptions & Daily Push Dispatcher
import json
import os
from flask import Blueprint, request, jsonify
from pywebpush import webpush, WebPushException

from app.config import (
    VAPID_PRIVATE_KEY,
    VAPID_CLAIMS,
    SUBSCRIPTIONS_FILE
)

push_bp = Blueprint("push", __name__)


def load_subscriptions():
    """Load subscriptions from disk so Render sleeping doesn't lose them."""
    if os.path.exists(SUBSCRIPTIONS_FILE):
        try:
            with open(SUBSCRIPTIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading subscriptions: {e}")
    return {}


def save_subscriptions(subscriptions):
    """Save subscriptions to disk for persistence across server restarts."""
    try:
        with open(SUBSCRIPTIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(subscriptions, f, indent=2)
    except Exception as e:
        print(f"Error saving subscriptions: {e}")


SUBSCRIPTIONS = load_subscriptions()


def dispatch_push(sub, title, body):
    """Deliver a single web push notification to a device."""
    payload = json.dumps({
        "title": title,
        "body": body
    })
    return webpush(
        subscription_info=sub,
        data=payload,
        vapid_private_key=VAPID_PRIVATE_KEY,
        vapid_claims=VAPID_CLAIMS
    )


@push_bp.route("/api/subscribe", methods=["POST"])
def subscribe():
    global SUBSCRIPTIONS
    data = request.get_json() or {}
    key = data.get("license_key", "anon")
    sub = data.get("subscription")

    if sub:
        SUBSCRIPTIONS[key] = sub
        save_subscriptions(SUBSCRIPTIONS)
        print(f"[Push] Saved subscription for user: {key}")

        # Send a welcome confirmation push
        try:
            dispatch_push(
                sub,
                "WatchWorthy Notifications",
                "Daily recommendations enabled! You will get drops even when the app is closed."
            )
        except Exception as e:
            print(f"[Push] Initial confirmation push skipped: {e}")

    return jsonify({"status": "success", "message": "Subscribed to 3x Daily Drops"})


@push_bp.route("/api/cron-push", methods=["GET", "POST"])
def cron_push():
    """
    Webhook endpoint for cron-job.org to ping 3x daily (9:00 AM, 2:00 PM, 8:30 PM).
    Dispatches push notifications to all subscribed devices even when app is closed.
    """
    global SUBSCRIPTIONS
    sent_count = 0
    expired_keys = []

    title = "WatchWorthy Daily Picks"
    body = "Hey, got some movies for you! Wanna see?"

    for key, sub in list(SUBSCRIPTIONS.items()):
        try:
            dispatch_push(sub, title, body)
            sent_count += 1
            print(f"[Push] Successfully sent to: {key}")
        except WebPushException as ex:
            print(f"[Push] WebPushException for {key}: {ex}")
            # If the subscription expired or user uninstalled, prune it
            if ex.response and ex.response.status_code in [404, 410]:
                expired_keys.append(key)
        except Exception as e:
            print(f"[Push] Unexpected error for {key}: {e}")

    # Remove any dead/expired subscriptions
    if expired_keys:
        for k in expired_keys:
            SUBSCRIPTIONS.pop(k, None)
        save_subscriptions(SUBSCRIPTIONS)

    return jsonify({
        "status": "success",
        "message": "3x Daily Drop Push Dispatched",
        "total_subscribers": len(SUBSCRIPTIONS),
        "notifications_sent": sent_count,
        "pruned_expired": len(expired_keys)
    })


@push_bp.route("/api/test-push", methods=["GET", "POST"])
def test_push():
    """Manual test endpoint to verify push notifications on demand."""
    return cron_push()
