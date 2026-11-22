# Branch: Web Push Subscriptions & Daily Push Dispatcher
import json
import os
import time
import urllib.request
import urllib.error
from flask import Blueprint, request, jsonify
from pywebpush import webpush, WebPushException

from app.config import (
    VAPID_PRIVATE_KEY,
    VAPID_CLAIMS,
    SUBSCRIPTIONS_FILE,
    FIREBASE_API_KEY,
    FIRESTORE_SUBSCRIPTIONS_URL
)

push_bp = Blueprint("push", __name__)


# -------------------------------------------------------------
# Cloud Database (Firestore) Helpers - Permanent Across Render Sleeps
# -------------------------------------------------------------
def fetch_firestore_subscriptions():
    """Fetch all subscriptions from Firebase Firestore cloud database."""
    url = f"{FIRESTORE_SUBSCRIPTIONS_URL}?key={FIREBASE_API_KEY}"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            subs = {}
            for doc in data.get("documents", []):
                fields = doc.get("fields", {})
                raw_sub = fields.get("subscription", {}).get("stringValue")
                key = doc.get("name", "").split("/")[-1]
                if raw_sub and key:
                    try:
                        subs[key] = json.loads(raw_sub)
                    except Exception:
                        pass
            return subs
    except Exception as e:
        print(f"[Push Cloud] Firestore fetch error: {e}")
        return {}


def save_firestore_subscription(key, sub_dict):
    """Save a subscription to Firebase Firestore cloud database."""
    url = f"{FIRESTORE_SUBSCRIPTIONS_URL}/{key}?key={FIREBASE_API_KEY}"
    payload = {
        "fields": {
            "subscription": {"stringValue": json.dumps(sub_dict)},
            "updatedAt": {"integerValue": str(int(time.time() * 1000))}
        }
    }
    data = json.dumps(payload).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="PATCH")
        with urllib.request.urlopen(req, timeout=8):
            return True
    except Exception as e:
        print(f"[Push Cloud] Firestore save error for {key}: {e}")
        return False


def delete_firestore_subscription(key):
    """Remove an expired subscription from Firebase Firestore."""
    url = f"{FIRESTORE_SUBSCRIPTIONS_URL}/{key}?key={FIREBASE_API_KEY}"
    try:
        req = urllib.request.Request(url, method="DELETE")
        with urllib.request.urlopen(req, timeout=8):
            return True
    except Exception as e:
        print(f"[Push Cloud] Firestore delete error for {key}: {e}")
        return False


# -------------------------------------------------------------
# Local Fallback File Cache
# -------------------------------------------------------------
def load_local_subscriptions():
    if os.path.exists(SUBSCRIPTIONS_FILE):
        try:
            with open(SUBSCRIPTIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_local_subscriptions(subscriptions):
    try:
        with open(SUBSCRIPTIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(subscriptions, f, indent=2)
    except Exception:
        pass


def get_all_subscriptions():
    """Merge cloud subscriptions with local cache so zero devices are missed."""
    cloud_subs = fetch_firestore_subscriptions()
    local_subs = load_local_subscriptions()
    merged = {**local_subs, **cloud_subs}
    return merged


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
        vapid_claims=VAPID_CLAIMS,
        ttl=86400
    )


# -------------------------------------------------------------
# Endpoints
# -------------------------------------------------------------
@push_bp.route("/api/subscribe", methods=["POST"])
def subscribe():
    data = request.get_json() or {}
    key = data.get("license_key", "anon")
    sub = data.get("subscription")

    if sub:
        # Save to both Firestore (permanent cloud) and local cache
        save_firestore_subscription(key, sub)
        local_subs = load_local_subscriptions()
        local_subs[key] = sub
        save_local_subscriptions(local_subs)
        print(f"[Push] Saved subscription for user: {key}")

        # Send instant welcome verification push
        try:
            dispatch_push(
                sub,
                "ChilliPick Notifications",
                "Daily recommendations enabled! You will get drops even when the app is closed."
            )
        except Exception as e:
            print(f"[Push] Initial verification push: {e}")

    return jsonify({"status": "success", "message": "Subscribed to 3x Daily Drops"})


def get_hooking_message():
    """
    Generates rich, psychology-based notification copy tailored to the exact day & time.
    Weekdays: Lunch (1:15 PM) & Prime Bedtime (9:30 PM)
    Weekends: Lazy Morning (9:00 AM), Afternoon Matinee (3:00 PM), Late Night (9:45 PM)
    """
    import datetime
    # Use IST (UTC+5:30) as baseline
    now_ist = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
    day = now_ist.weekday()  # 0 = Monday, ..., 5 = Saturday, 6 = Sunday
    mins = now_ist.hour * 60 + now_ist.minute

    # Weekend (Saturday = 5, Sunday = 6)
    if day in [5, 6]:
        if mins >= 21 * 60:
            if day == 5:
                return "🌌 Saturday Late Night Binge", "No alarm tomorrow! Tonight's epic recommendation is ready 🍿"
            else:
                return "🌙 Sunday Wind-Down", "Calm, gripping watch to ease you into the week ahead."
        elif mins >= 14 * 60:
            return "🍿 Weekend Matinee", "Afternoon downtime: perfect moment for an anime or movie."
        else:
            if day == 5:
                return "☕ Lazy Saturday Morning", "Still in bed? Here's the coziest watch to start your weekend."
            else:
                return "🥞 Sunday Serenity", "Slow coffee & a feel-good recommendation waiting for you."

    # Weekdays (Monday = 0 to Friday = 4)
    if mins >= 20 * 60:
        evening_hooks = {
            0: ("🍿 Monday Decompress", "Survive Monday? You earned a great movie tonight."),
            1: ("🎬 Tuesday Chill Pick", "Dim the lights: your psychological taste match is ready."),
            2: ("🛋️ Midweek Unwind", "Halfway through the week. Relax with tonight's feature."),
            3: ("🌙 Almost Friday", "One more day to go! Relax with tonight's top recommendation."),
            4: ("🔥 Weekend Vault Unlocked", "Work is DONE! High-octane binging starts right now 🍿")
        }
        return evening_hooks.get(day, ("🍿 Prime Time Chill", "Tonight's top recommendation is ready!"))
    else:
        lunch_hooks = {
            0: ("🍱 Monday Fuel", "Power through your week with a quick lunch break pick."),
            1: ("☕ Quick Escape", "Mid-day breather: check out this hidden gem."),
            2: ("🐪 Wednesday Breather", "Lunchtime radar: add this to your watchlist for tonight."),
            3: ("🍱 Lunch Radar", "One tap to preview tonight's movie before heading back."),
            4: ("🎉 Friday Energy", "The weekend is almost here! Got your watchlist ready?")
        }
        return lunch_hooks.get(day, ("🍱 Lunch Break Pick", "Need something good for your break? Check this out!"))


@push_bp.route("/api/cron-push", methods=["GET", "POST"])
def cron_push():
    """
    Webhook endpoint for cron-job.org to ping 3x daily:
    1. 1:15 PM (Lunch Break)
    2. 6:45 PM (Shift Over / Commute)
    3. 9:30 PM (Prime Time Bedtime Watch)
    """
    subscriptions = get_all_subscriptions()
    sent_count = 0
    expired_keys = []
    errors = []

    title, body = get_hooking_message()

    for key, sub in list(subscriptions.items()):
        try:
            dispatch_push(sub, title, body)
            sent_count += 1
            print(f"[Push] Successfully sent to: {key}")
        except WebPushException as ex:
            err_details = f"WebPushException for {key}: {ex}"
            if ex.response is not None:
                err_details += f" (Status {ex.response.status_code}: {ex.response.text})"
            print(f"[Push] {err_details}")
            errors.append(err_details)
            if ex.response is not None and ex.response.status_code in [404, 410]:
                expired_keys.append(key)
        except Exception as e:
            err_details = f"Unexpected error for {key}: {type(e).__name__}: {str(e)}"
            print(f"[Push] {err_details}")
            errors.append(err_details)

    # Remove dead subscriptions from both Firestore and local file
    if expired_keys:
        for k in expired_keys:
            delete_firestore_subscription(k)
            subscriptions.pop(k, None)
        save_local_subscriptions(subscriptions)

    return jsonify({
        "status": "success",
        "message": "Daily Drop Push Dispatched",
        "total_subscribers": len(subscriptions),
        "notifications_sent": sent_count,
        "pruned_expired": len(expired_keys),
        "errors": errors
    })
