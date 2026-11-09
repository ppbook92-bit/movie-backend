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
# ==========================================
# === BLOCK 2: GEMINI AI ENGINE          ===
# ==========================================
FREE_MODELS = [
    'gemini-3.5-flash-lite',
    'gemini-3.8-flash',
    'gemini-3.6-flash'
]

def ask_gemini(prompt):
    """Sends any prompt to Gemini using multi-key rotation and fast free models."""
    raw_keys = os.getenv("GEMINI_KEYS", "")
    api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    if not api_keys:
        return "Error: No API keys found in Render environment."

    last_error = ""
    for key in api_keys:
        genai.configure(api_key=key)
        for model_name in FREE_MODELS:
            try:
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(prompt)
                return response.text.strip()
            except Exception as e:
                last_error = str(e)
                if "429" in last_error or "quota" in last_error.lower() or "404" in last_error:
                    continue
                else:
                    return f"API Error: {last_error}"

    return f"Error: All keys/models exhausted. Last error: {last_error}"
# === END OF BLOCK 2 ===
# ==========================================
# === BLOCK 3: PSYCHOLOGICAL MAP BUILDER ===
# ==========================================
def update_psychological_map(current_map, new_user_input, watched_list):
    """Updates and solidifies the user's permanent psychological taste profile."""
    watched_str = ", ".join(watched_list) if watched_list else "None recorded yet"
    
    map_prompt = f"""
    You are the WatchWorthy Psychological Profiler. Your job is to maintain a deep, evolving psychological taste map of this user based on their inputs and watch history.

    EXISTING PSYCHOLOGICAL MAP:
    {current_map if current_map else "New user - no profile built yet."}

    ALREADY WATCHED / LIKED TITLES:
    {watched_str}

    LATEST USER MESSAGE:
    "{new_user_input}"

    INSTRUCTIONS:
    Merge the latest user message into the existing map. Do NOT erase past preferences unless the user explicitly says their taste changed. Output ONLY the updated psychological map using these exact 5 bullet points (keep it dense, sharp, and under 120 words):
    - Core Aesthetic & Era:
    - Emotional & Psychological Vibe:
    - Pacing, Themes & Tropes:
    - Specific Anchor Titles:
    - Hard Avoids / Dislikes:
    """
    
    updated_map = ask_gemini(map_prompt)
    
    # Safety check: if the API returns an error string, keep the old map safe
    if updated_map.startswith("Error:") or updated_map.startswith("API Error:"):
        return current_map
        
    return updated_map
# === END OF BLOCK 3 ===


