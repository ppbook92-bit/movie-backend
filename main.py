# ==========================================
# === BLOCK 1: SETUP & FIREBASE DATABASE ===
# ==========================================
import os
import json
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai

app = Flask(__name__)
CORS(app)

# Your exact otakupulse-db Firebase details
FIREBASE_PROJECT_ID = "otakupulse-db"
FIREBASE_API_KEY = "AIzaSyBP3E9bEJjGy0lmUZa6WaQc3qFATq-rRXM"
FIRESTORE_URL = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/users"

def get_user_db(user_id):
    """Fetches the user's data from Firebase. Returns a clean dict."""
    url = f"{FIRESTORE_URL}/{user_id}?key={FIREBASE_API_KEY}"
    try:
        res = requests.get(url, timeout=10)
        if res.status_code == 200:
            doc = res.json()
            raw_json = doc.get("fields", {}).get("user_data", {}).get("stringValue", "{}")
            return json.loads(raw_json)
    except Exception as e:
        print(f"Firebase Read Error: {e}")
    
    # Default profile if user is brand new
    return {
        "psychological_map": "",
        "movie_vault": [],
        "current_part": 0,
        "watched_list": []
    }

def save_user_db(user_id, data_dict):
    """Saves the user's updated dictionary straight into Firebase."""
    url = f"{FIRESTORE_URL}/{user_id}?key={FIREBASE_API_KEY}"
    payload = {
        "fields": {
            "user_data": {
                "stringValue": json.dumps(data_dict)
            }
        }
    }
    try:
        requests.patch(url, json=payload, timeout=10)
        return True
    except Exception as e:
        print(f"Firebase Write Error: {e}")
        return False
# === END OF BLOCK 1 ===


# Temporary server runner so Render doesn't crash while we build Block 2
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
