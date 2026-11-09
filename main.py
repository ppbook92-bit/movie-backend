from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import json
import requests
import random
import datetime

app = Flask(__name__)
# Explicitly force CORS to allow all connections from your frontend
CORS(app, resources={r"/*": {"origins": "*"}})

# Health check route for your cron-job
@app.route('/', methods=['GET'])
def health_check():
    return "WatchWorthy Backend is awake and ready!", 200

# ==========================================
# (Keep your Firebase variables below this line exactly as they are)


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
# ==========================================
# === BLOCK 4: 35-MOVIE SLICER & VAULT   ===
# ==========================================
def decide_or_generate(psych_map, user_input, watched_list):
    """Decides whether to ask a clarifying question or generate & slice 35 movies into 7 parts of 5."""
    watched_str = ", ".join(watched_list) if watched_list else "None"
    
    curator_prompt = f"""
    You are the WatchWorthy Curator.
    
    USER PSYCHOLOGICAL MAP:
    {psych_map}
    
    ALREADY WATCHED (DO NOT RECOMMEND THESE):
    {watched_str}
    
    LATEST USER INPUT:
    "{user_input}"
    
    RULE 1: If the user hasn't given enough detail to lock in both an anchor movie/show AND a specific vibe/aesthetic, ask ONE short, sharp question to narrow it down. Start your response with the exact tag [QUESTION] followed by your question.
    RULE 2: If the Psychological Map and user input already contain enough detail (both a title reference and the vibe they like), IMMEDIATELY generate 35 highly-specific, non-mainstream recommendations that match their map.
    RULE 3: When generating the 35 titles, start your response with the exact tag [BATCH_35] on the first line. Do NOT write any intro or outro text. Format each item as:
    <b>Title (Year)</b> - One punchy sentence explaining why it fits their psychological vibe.
    Separate each of the 35 items strictly with the symbol |||
    """
    
    raw_reply = ask_gemini(curator_prompt)
    
    # If Gemini returns an error or asks a clarifying question
    if "[QUESTION]" in raw_reply or raw_reply.startswith("Error:") or raw_reply.startswith("API Error:"):
        clean_q = raw_reply.replace("[QUESTION]", "").strip()
        return {"type": "question", "content": clean_q}
        
    # Otherwise, parse the 35 movies and slice into 7 parts of 5
    clean_batch = raw_reply.replace("[BATCH_35]", "").strip()
    movie_items = [m.strip() for m in clean_batch.split("|||") if m.strip()]
    
    # Fallback split by newline if the model ever forgets |||
    if len(movie_items) < 5:
        movie_items = [line.strip() for line in clean_batch.split("\n") if line.strip()]
        
    # Slice into 7 parts of 5 movies each
    parts_of_5 = [movie_items[i:i + 5] for i in range(0, len(movie_items), 5)][:7]
    
    return {"type": "vault", "parts": parts_of_5}

def format_batch_html(batch_movies, part_number, total_parts=7):
    """Formats a single part (5 movies) with interactive HTML checkboxes."""
    html = f"<div style='margin-bottom:8px; color:#00ffcc; font-weight:bold;'>Part {part_number} of {total_parts} (5 Curated Picks)</div>"
    for idx, movie_text in enumerate(batch_movies):
        # Clean leading numbers like '1. ' so the list looks clean next to checkboxes
        cleaned_text = movie_text.lstrip("0123456789.- ")
        html += f"""
        <label style='display:flex; align-items:flex-start; gap:10px; margin-bottom:12px; padding:8px; background:#0d1117; border-radius:8px; border:1px solid #30363d; cursor:pointer;'>
            <input type='checkbox' class='watch-check' value="{cleaned_text[:60].replace('"', '')}" style='margin-top:4px; transform:scale(1.2); accent-color:#00ffcc;'>
            <span style='flex:1;'>{cleaned_text}</span>
        </label>
        """
    if part_number < total_parts:
        html += f"<div style='font-size:0.85rem; color:#8b949e; margin-top:8px;'>Tick any you've watched, or reply <b>next</b> to unlock Part {part_number + 1} of {total_parts} instantly from your vault.</div>"
    else:
        html += "<div style='font-size:0.85rem; color:#00ffcc; margin-top:8px;'>You finished all 7 parts! Tell me what vibe you want next to generate a fresh vault.</div>"
    return html
# === END OF BLOCK 4 ===
# ==========================================
# === BLOCK 5: ROLLING VAULT & ROUTER    ===
# ==========================================
import random

def merge_and_shuffle_vault(old_vault_chunks, new_movies_list, watched_list):
    """Combines unwatched old movies with new AI movies, shuffles them, and creates new 5-movie blocks."""
    unwatched_pool = []
    
    # 1. Extract all movies from previous vault that haven't been watched
    for chunk in old_vault_chunks:
        for movie in chunk:
            is_watched = any(watched_item in movie for watched_item in watched_list)
            if not is_watched and movie not in unwatched_pool:
                unwatched_pool.append(movie)
                
    # 2. Add the brand new 35 movies (making sure they aren't watched either)
    for movie in new_movies_list:
        is_watched = any(watched_item in movie for watched_item in watched_list)
        if not is_watched and movie not in unwatched_pool:
            unwatched_pool.append(movie)
            
    # 3. Shuffle the massive combined pool
    random.shuffle(unwatched_pool)
    
    # 4. Slice the new massive pool into new parts of 5
    new_chunks = [unwatched_pool[i:i + 5] for i in range(0, len(unwatched_pool), 5)]
    
    return new_chunks

@app.route('/api/chat', methods=['POST', 'OPTIONS'])
def chat():
    # 0. Instantly approve the browser's CORS security check
    if request.method == "OPTIONS":
        return jsonify({"status": "success"}), 200

    data = request.json or {}
    license_key = data.get("license_key", "").strip()
    # ... (Keep the rest of your chat code exactly as it is below this)
def chat():
    data = request.json or {}
    license_key = data.get("license_key", "").strip()
    user_input = data.get("user_input", "").strip()
    checked_movies = data.get("checked_movies", [])

    if not license_key:
        return jsonify({"status": "error", "message": "License key required."}), 401

    # 1. Load User Database from Firebase (Block 1)
    user_db = get_user_db(license_key)
    psych_map = user_db.get("psychological_map", "")
    vault = user_db.get("movie_vault", [])
    current_part = user_db.get("current_part", 0)
    watched_list = user_db.get("watched_list", [])

    # 2. Save any newly ticked checkboxes to their permanent watched list
    for item in checked_movies:
        if item and item not in watched_list:
            watched_list.append(item)

    # 3. Check if user wants the next part of their existing compounding vault
    trigger_words = ["next", "more", "next part", "next batch", "next 5"]
    if user_input.lower() in trigger_words and vault and current_part < len(vault):
        next_batch = vault[current_part]
        new_part_num = current_part + 1
        
        user_db["current_part"] = new_part_num
        user_db["watched_list"] = watched_list
        save_user_db(license_key, user_db)
        
        html_out = format_batch_html(next_batch, new_part_num, len(vault))
        return jsonify({"status": "success", "data": html_out})

    # 4. Otherwise, update Psychological Map with new input (Block 3)
    updated_map = update_psychological_map(psych_map, user_input, watched_list)
    user_db["psychological_map"] = updated_map
    user_db["watched_list"] = watched_list

    # 5. Decide whether to ask a follow-up question or generate fresh movies (Block 4)
    result = decide_or_generate(updated_map, user_input, watched_list)

    if result["type"] == "question":
        save_user_db(license_key, user_db)
        return jsonify({"status": "success", "data": result["content"]})

    # 6. If new movies generated, compound them with the old unwatched vault, shuffle, & store!
    new_movies = []
    for chunk in result["parts"]:
        new_movies.extend(chunk)
        
    if not new_movies:
        return jsonify({"status": "success", "data": "Tell me a bit more about the vibe or movie you want."})

    # Run the Shuffler logic
    compounded_vault = merge_and_shuffle_vault(vault, new_movies, watched_list)

    user_db["movie_vault"] = compounded_vault
    user_db["current_part"] = 1
    save_user_db(license_key, user_db)

    # Show the very first block of the newly compounded vault
    html_out = format_batch_html(compounded_vault[0], 1, len(compounded_vault))
    return jsonify({"status": "success", "data": html_out})

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
# === END OF BLOCK 5 ===
# ==========================================
# === BLOCK 6: DAILY GATEKEEPER ENGINE   ===
# ==========================================
import datetime

@app.route('/api/daily-gatekeeper', methods=['GET', 'POST'])
def daily_gatekeeper():
    """
    Triggered once every 24 hours (e.g., via cron-job.org).
    Scans all users and prepares their Gatekeeper logic for daily push notifications.
    """
    url = f"{FIRESTORE_URL}?key={FIREBASE_API_KEY}"
    
    try:
        res = requests.get(url, timeout=10)
        if res.status_code != 200:
            return jsonify({"status": "error", "message": "Failed to fetch users from Firebase"}), 500
            
        docs = res.json().get("documents", [])
        users_processed = 0
        
        for doc in docs:
            user_id = doc["name"].split("/")[-1]
            raw_json = doc.get("fields", {}).get("user_data", {}).get("stringValue", "{}")
            user_db = json.loads(raw_json)
            
            vault = user_db.get("movie_vault", [])
            watched_count = len(user_db.get("watched_list", []))
            current_part = user_db.get("current_part", 1)
            
            # --- THE GATEKEEPER LOGIC ---
            # If they have a vault, this is where we trigger the Web Push Notification payload
            # using Firebase Cloud Messaging (FCM) device tokens.
            # Message: "Your psychological picks are waiting! Tap to unlock your daily drop."
            
            users_processed += 1
            
        return jsonify({
            "status": "success", 
            "message": f"Gatekeeper ran successfully! Processed {users_processed} users for Daily Drops."
        })
        
    except Exception as e:
        return jsonify({"status": "error", "message": f"Gatekeeper Error: {str(e)}"}), 500
# === END OF BLOCK 6 ===


