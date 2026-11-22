import os

# Exact 9 environment variable names stored in Render
ENV_KEY_NAMES = [
    "GEMINI_API_KEY",
    "GEMINI_API_KEY1",
    "GEMINI_API_KEY2",
    "GEMINI_API_KEY3",
    "GEMINI_API_KEY4",
    "GEMINI_API_KEY5",
    "GEMINI_API_KEY6",
    "GEMINI_API_KEY7",
    "GEMINI_API_KEY8"
]

# All 6 free-tier models in order of priority
FREE_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemma-4-31b-it",
    "gemma-4-26b-a4b-it"
]

PORT = int(os.environ.get("PORT", 10000))

# VAPID Keys for Web Push Notifications
VAPID_PUBLIC_KEY = os.environ.get(
    "VAPID_PUBLIC_KEY",
    "BGOaPRgOaYe3JmZJs8rnLgEWRwfzvOIudCcBC4QtvX2z4pMiuqx9ititfYp5GHKj2TBawBVPIbX928qzTiX-B4g"
).strip().strip("'\"")

VAPID_PRIVATE_KEY = os.environ.get(
    "VAPID_PRIVATE_KEY",
    "x1IZCa395FpX1xbznpj9GNALDv-UbP9qsBF87OvjfMg"
).strip().strip("'\"")

claim_sub = os.environ.get("VAPID_CLAIMS_SUB", "mailto:ppbook92@gmail.com").strip().strip("'\"")
if not claim_sub.startswith("mailto:"):
    claim_sub = f"mailto:{claim_sub}"
VAPID_CLAIMS = {
    "sub": claim_sub
}

# Firebase Firestore Permanent Cloud Database Config
FIREBASE_API_KEY = "AIzaSyBP3E9bEJjGy0lmUZa6WaQc3qFATq-rRXM"
FIRESTORE_SUBSCRIPTIONS_URL = "https://firestore.googleapis.com/v1/projects/otakupulse-db/databases/(default)/documents/subscriptions"

# Local fallback file path for subscriptions
SUBSCRIPTIONS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "subscriptions.json"
)


def load_api_keys():
    keys = []
    for name in ENV_KEY_NAMES:
        val = os.environ.get(name, "").strip()
        if val:
            keys.append(val)
    return keys
