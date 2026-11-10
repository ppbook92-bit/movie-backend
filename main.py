from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import json
import requests
import random
import datetime
import google.generativeai as genai

app = Flask(__name__)
# Explicitly force CORS to allow all connections from your frontend
CORS(app, resources={r"/*": {"origins": "*"}})

# Health check route for your cron-job
@app.route('/', methods=['GET'])
def health_check():
    return "WatchWorthy Backend is awake and ready!", 200

# ==========================================
# === BLOCK 1: FIREBASE CONFIG           ===
# ==========================================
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

# ==========================================
# === BLOCK 4: 35-MOVIE SLICER & VAULT   ===
# ==========================================
def decide_or_generate(psych_map, user_input, watched_list):
    """Decides whether to ask a clarifying question or generate & slice 35 movies into 7 parts of 5."""
    watched_str = ", ".join(watched_list) if watched_list else "None"
    
    curator_prompt = f"""
    You are the WatchWorthy Curator.
    
    USER PSYCHOLOGICAL MAP (Their overall flavor):
    {psych_map}
    
    ALREADY WATCHED:
    {watched_str}
    
    LATEST USER INPUT (Their immediate demand):
    "{user_input}"
    
    CRITICAL MANDATE - ZERO TOLERANCE:
    1. The LATEST USER INPUT is absolute law. If they ask for a genre like "horror", ALL 35 TITLES MUST BE THAT EXACT GENRE. 
    2. ZERO PADDING: You are strictly forbidden from padding the list with other genres from their map just to hit the 35 count. If you run out of obvious choices, dig into highly obscure, international, or indie titles of the REQUESTED GENRE.
    3. The Psychological Map is ONLY for styling the requested genre. Do not include romance or slice-of-life unless they explicitly asked for it today.

    RULE 2: Start your response with the exact tag [BATCH_35] on the first line. Do NOT write any intro/outro text. Format each item as:
    <b>Title (Year)</b> - One punchy sentence explaining why it fits their IMMEDIATE request.
    Separate each of the 35 items strictly with the symbol |||
    
    RULE 3: If you absolutely must ask ONE short question to narrow down their request, start your response with [QUESTION].
    """
    
    raw_reply = ask_gemini(curator_prompt)
    
    if "[QUESTION]" in raw_reply or raw_reply.startswith("Error:") or raw_reply.startswith("API Error:"):
        clean_q = raw_reply.replace("[QUESTION]", "").strip()
        return {"type": "question", "content": clean_q}
        
    clean_batch = raw_reply.replace("[BATCH_35]", "").strip()
    movie_items = [m.strip() for m in clean_batch.split("|||") if m.strip()]
    
    if len(movie_items) < 5:
        movie_items = [line.strip() for line in clean_batch.split("\n") if line.strip()]
        
    parts_of_5 = [movie_items[i:i + 5] for i in range(0, len(movie_items), 5)][:7]
    return {"type": "vault", "parts": parts_of_5}

def format_batch_html(batch_movies, part_number, total_parts):
    """Formats a single part with interactive checkboxes and a Next Button."""
    html = f"<div style='margin-bottom:8px; color:#00ffcc; font-weight:bold;'>Your Daily Drop (5 Picks)</div>"
    for idx, movie_text in enumerate(batch_movies):
        cleaned_text = movie_text.lstrip("0123456789.- ")
        html += f"""
        <label style='display:flex; align-items:flex-start; gap:10px; margin-bottom:12px; padding:8px; background:#0d1117; border-radius:8px; border:1px solid #30363d; cursor:pointer;'>
            <input type='checkbox' class='watch-check' value="{cleaned_text[:60].replace('"', '')}" style='margin-top:4px; transform:scale(1.2); accent-color:#00ffcc;'>
            <span style='flex:1;'>{cleaned_text}</span>
        </label>
        """
    if part_number < total_parts:
        html += f"""
        <div style='margin-top:12px; text-align:center;'>
            <button onclick='requestNextVault()' style='background:#00ffcc; color:black; border:none; padding:10px 20px; border-radius:20px; font-weight:bold; cursor:pointer; width:100%;'>Give me the next drop ➡️</button>
        </div>
        """
    else:
        html += "<div style='font-size:0.85rem; color:#00ffcc; margin-top:8px;'>You've cleared the vault! Tell me what vibe you want to hunt for next.</div>"
    return html
# === END OF BLOCK 4 ===

# ==========================================
# === BLOCK 5: ROLLING VAULT & ROUTER    ===
# ==========================================
def merge_and_shuffle_vault(old_vault_chunks, new_movies_list, watched_list):
    unwatched_pool = []
    for chunk in old_vault_chunks:
        for movie in chunk:
            if not any(w in movie for w in watched_list) and movie not in unwatched_pool:
                unwatched_pool.append(movie)
                
    for movie in new_movies_list:
        if not any(w in movie for w in watched_list) and movie not in unwatched_pool:
            unwatched_pool.append(movie)
            
    random.shuffle(unwatched_pool)
    return [unwatched_pool[i:i + 5] for i in range(0, len(unwatched_pool), 5)]

@app.route('/api/chat', methods=['POST', 'OPTIONS'])
def chat():
    if request.method == "OPTIONS":
        return jsonify({"status": "success"}), 200

    data = request.json or {}
    license_key = data.get("license_key", "").strip()
    user_input = data.get("user_input", "").strip()
    checked_movies = data.get("checked_movies", [])

    if not license_key:
        return jsonify({"status": "error", "message": "License key required."}), 401

    user_db = get_user_db(license_key)
    psych_map = user_db.get("psychological_map", "")
    vault = user_db.get("movie_vault", [])
    current_part = user_db.get("current_part", 0)
    watched_list = user_db.get("watched_list", [])

    for item in checked_movies:
        if item and item not in watched_list:
            watched_list.append(item)

    # STRICT BUTTON CHECK
    if user_input == "[NEXT_VAULT_PART]":
        if vault and current_part < len(vault):
            next_batch = vault[current_part]
            new_part_num = current_part + 1
            user_db["current_part"] = new_part_num
            user_db["watched_list"] = watched_list
            save_user_db(license_key, user_db)
            return jsonify({"status": "success", "data": format_batch_html(next_batch, new_part_num, len(vault))})
        else:
            return jsonify({"status": "success", "data": "Vault empty! Type a new vibe to generate more."})

    updated_map = update_psychological_map(psych_map, user_input, watched_list)
    user_db["psychological_map"] = updated_map
    user_db["watched_list"] = watched_list

    result = decide_or_generate(updated_map, user_input, watched_list)
    if result["type"] == "question":
        save_user_db(license_key, user_db)
        return jsonify({"status": "success", "data": result["content"]})

    new_movies = []
    for chunk in result["parts"]:
        new_movies.extend(chunk)
        
    compounded_vault = merge_and_shuffle_vault(vault, new_movies, watched_list)
    user_db["movie_vault"] = compounded_vault
    user_db["current_part"] = 1
    save_user_db(license_key, user_db)

    return jsonify({"status": "success", "data": format_batch_html(compounded_vault[0], 1, len(compounded_vault))})

# ==========================================
# === BLOCK 6: DAILY GATEKEEPER ENGINE   ===
# ==========================================
@app.route('/api/daily-gatekeeper', methods=['GET', 'POST'])
def daily_gatekeeper():
    """
    Triggered once every 24 hours via cron-job.org.
    Auto-refills empty vaults and prepares push notifications.
    """
    url = f"{FIRESTORE_URL}?key={FIREBASE_API_KEY}"
    
    try:
        res = requests.get(url, timeout=10)
        if res.status_code != 200:
            return jsonify({"status": "error", "message": "Failed to fetch users"}), 500
            
        docs = res.json().get("documents", [])
        users_processed = 0
        refills_triggered = 0
        
        for doc in docs:
            user_id = doc["name"].split("/")[-1]
            raw_json = doc.get("fields", {}).get("user_data", {}).get("stringValue", "{}")
            user_db = json.loads(raw_json)
            
            psych_map = user_db.get("psychological_map", "")
            vault = user_db.get("movie_vault", [])
            current_part = user_db.get("current_part", 1)
            watched_list = user_db.get("watched_list", [])
            
            # THE AUTO-REFILL ENGINE
            # If the user has a map but their vault is empty (or they finished it)
            if psych_map and (not vault or current_part >= len(vault)):
                # Silently ask the AI for a new batch based purely on their map
                hidden_prompt = "My vault is empty. Generate a fresh batch of movies based strictly on my psychological map."
                result = decide_or_generate(psych_map, hidden_prompt, watched_list)
                
                if result["type"] == "vault":
                    user_db["movie_vault"] = result["parts"]
                    user_db["current_part"] = 0 # Reset to the beginning
                    save_user_db(user_id, user_db)
                    refills_triggered += 1

            # --- FIREBASE CLOUD MESSAGING (FCM) PLACEHOLDER ---
            # Code to send notification: "Your Daily Drop is ready!" goes here.
            
            users_processed += 1
            
        return jsonify({
            "status": "success", 
            "message": f"Gatekeeper ran! Processed {users_processed} users. Auto-refilled {refills_triggered} empty vaults."
        })
        
    except Exception as e:
        return jsonify({"status": "error", "message": f"Gatekeeper Error: {str(e)}"}), 500
# === END OF BLOCK 6 ===
# ==========================================
# === BLOCK 7: NOTIFICATIONS & GATEKEEPER ==
# ==========================================
@app.route('/api/subscribe', methods=['POST', 'OPTIONS'])
def subscribe():
    """Saves the user's mobile push token to their Firebase profile."""
    if request.method == "OPTIONS":
        return jsonify({"status": "success"}), 200
        
    data = request.json or {}
    license_key = data.get("license_key")
    sub = data.get("subscription")
    
    if not license_key or not sub:
        return jsonify({"status": "error", "message": "Missing token"}), 400
        
    user_db = get_user_db(license_key)
    user_db["push_subscription"] = sub
    save_user_db(license_key, user_db)
    
    return jsonify({"status": "success", "message": "Phone linked!"})

@app.route('/api/daily-gatekeeper', methods=['GET', 'POST'])
def daily_gatekeeper():
    """Triggered by cron-job.org. Refills vaults and fires phone notifications."""
    try:
        from pywebpush import webpush, WebPushException
    except ImportError:
        return jsonify({"status": "error", "message": "pywebpush library missing"}), 500

    url = f"{FIRESTORE_URL}?key={FIREBASE_API_KEY}"
    vapid_private = os.environ.get("VAPID_PRIVATE_KEY")
    
    try:
        res = requests.get(url, timeout=10)
        if res.status_code != 200:
            return jsonify({"status": "error", "message": "Failed to fetch users"}), 500
            
        docs = res.json().get("documents", [])
        users_processed = 0
        refills = 0
        pushes = 0
        
        for doc in docs:
            user_id = doc["name"].split("/")[-1]
            raw_json = doc.get("fields", {}).get("user_data", {}).get("stringValue", "{}")
            import json
            user_db = json.loads(raw_json)
            
            psych_map = user_db.get("psychological_map", "")
            vault = user_db.get("movie_vault", [])
            current_part = user_db.get("current_part", 1)
            watched_list = user_db.get("watched_list", [])
            push_sub = user_db.get("push_subscription")
            
            # 1. THE AUTO-REFILL ENGINE
            if psych_map and (not vault or current_part >= len(vault)):
                hidden_prompt = "My vault is empty. Generate a fresh batch of movies based strictly on my psychological map."
                result = decide_or_generate(psych_map, hidden_prompt, watched_list)
                if result["type"] == "vault":
                    user_db["movie_vault"] = result["parts"]
                    user_db["current_part"] = 0
                    save_user_db(user_id, user_db)
                    refills += 1

            # 2. FIRE THE PHONE NOTIFICATION
            if push_sub and vapid_private:
                try:
                    webpush(
                        subscription_info=push_sub,
                        data=json.dumps({"title": "WatchWorthy", "body": "Your next Daily Drop is ready! Tap to open."}),
                        vapid_private_key=vapid_private,
                        vapid_claims={"sub": "mailto:admin@watchworthy.com"}
                    )
                    pushes += 1
                except WebPushException as ex:
                    print(f"Push failed for {user_id}: {ex}")
            
            users_processed += 1
            
        return jsonify({
            "status": "success", 
            "message": f"Processed {users_processed} users. Refilled {refills} vaults. Sent {pushes} alerts."
        })
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
# === END OF BLOCK 7 ===

# ==========================================
# === SERVER LAUNCHER (MUST BE AT THE VERY BOTTOM) ===
# ==========================================
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
