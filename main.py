import os
import json
import time
import re
import urllib.request
import urllib.error
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

SUBSCRIPTIONS = {}

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "online", "message": "WatchWorthy v6.0 Engine is live!"})

@app.route("/api/subscribe", methods=["POST"])
def subscribe():
    data = request.get_json() or {}
    key = data.get("license_key", "anon")
    sub = data.get("subscription")
    if sub:
        SUBSCRIPTIONS[key] = sub
    return jsonify({"status": "success", "message": "Subscribed to 3x Daily Drops"})

def extract_json_array(raw_text):
    clean = raw_text.replace('```json', '').replace('```', '').strip()
    start_idx = clean.find('[')
    end_idx = clean.rfind(']')
    if start_idx != -1 and end_idx != -1:
        clean = clean[start_idx:end_idx+1]
    # Remove trailing commas before closing brackets that break json.loads
    clean = re.sub(r',\s*([\]}])', r'\1', clean)
    return json.loads(clean)

def call_gemini_batch(user_prompt, checked_movies, vibe_history, exclude_titles):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    
    if not api_key:
        return None, "GEMINI_API_KEY not found in Render Environment Variables."
    
    # Official active 2026 Free-Tier Models in priority order
    free_models = [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.7-flash",
        "gemini-3.6-flash",
        "gemini-3.1-flash-lite"
    ]
    
    watched_str = ", ".join(checked_movies[-50:]) if checked_movies else "None yet"
    vibes_str = ", ".join(vibe_history[-15:]) if vibe_history else "High-rated cinema and anime"
    exclude_str = ", ".join(exclude_titles[-100:]) if exclude_titles else "None"
    
    system_prompt = f"""You are the WatchWorthy Master Vault Engine.
USER PSYCHOLOGICAL MAP:
- Watched & Liked Titles: [{watched_str}]
- Cumulative Vibe History (Blend these tastes): [{vibes_str}]
- STRICT EXCLUSION LIST (Never recommend these): [{exclude_str}]

CURRENT TASK:
{user_prompt}

CRITICAL RULES:
1. Return EXACTLY 35 unique recommendations as a JSON array.
2. Keep "desc" under 16 words.
3. Set "is_movie": true for live-action movies/shows, and "is_movie": false strictly for Anime.
4. Every object must have exact keys: {{"title": "Exact Title", "year": "2014", "desc": "Brief plot.", "is_movie": true}}"""

    payload = {
        "contents": [{"parts": [{"text": system_prompt}]}],
        "generationConfig": {
            "temperature": 0.8,
            "responseMimeType": "application/json"
        }
    }
    
    data = json.dumps(payload).encode('utf-8')
    headers = {'Content-Type': 'application/json'}
    last_error = ""
    
    for model in free_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        req = urllib.request.Request(url, data=data, headers=headers)
        
        try:
            with urllib.request.urlopen(req, timeout=35) as response:
                result = json.loads(response.read().decode('utf-8'))
                text_response = result['candidates'][0]['content']['parts'][0]['text']
                parsed = extract_json_array(text_response)
                if isinstance(parsed, list) and len(parsed) >= 5:
                    return parsed, None
        except urllib.error.HTTPError as he:
            err_body = he.read().decode('utf-8', errors='ignore')
            print(f"HTTPError on {model} ({he.code}): {err_body}")
            last_error = f"HTTP {he.code} on {model}"
            if he.code == 429:
                time.sleep(1.5)
            continue
        except Exception as e:
            print(f"Model {model} failed: {e}. Trying next...")
            last_error = str(e)
            continue
            
    return None, last_error or "All models busy."

def render_cards_html(recommendations, checked_movies, header_title="Your Recommendations"):
    cards_html = ""
    for rec in recommendations:
        title = str(rec.get("title", "Unknown")).replace('"', '&quot;')
        year = str(rec.get("year", "N/A"))
        desc = str(rec.get("desc", "No description provided."))
        is_movie = rec.get("is_movie", True)
        
        is_movie_str = "true" if is_movie else "false"
        is_checked = title in checked_movies

        cards_html += f"""
        <div class="movie-card-label" data-ismovie="{is_movie_str}">
            <div class="poster-column">
                <input type="checkbox" class="watch-check" value="{title}" onchange="syncCheck(this)" {"checked" if is_checked else ""}>
                <div class="poster-container"></div>
            </div>
            <div class="movie-text-content">
                <b>{title}</b> ({year}) - {desc}
            </div>
        </div>
        """

    return f"""
    <div style="margin-bottom: 8px; font-weight: bold; color: #00ffcc;">{header_title}</div>
    {cards_html}
    <div style="margin-top: 10px; text-align: center;">
        <button class="action-btn" style="display:inline-block; background:#238636; color:white; border:none; padding:8px 16px; border-radius:6px; font-weight:bold; cursor:pointer;" onclick="requestNextVault()">Get Next Vault Drop</button>
    </div>
    """

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json() or {}
    user_input = data.get("user_input", "").strip()
    checked_movies = data.get("checked_movies", [])
    vibe_history = data.get("vibe_history", [])
    exclude_titles = data.get("exclude_titles", [])

    if "[REFILL_VAULT]" in user_input.upper():
        prompt = "Generate 35 fresh movies/anime that blend the user's Cumulative Vibe History and Psychological Map of watched titles."
    else:
        prompt = f"PRIORITY OVERRIDE: The user explicitly asked for '{user_input}'. Generate 35 recommendations strictly matching '{user_input}', while respecting their Psychological Map."

    batch_35, err_msg = call_gemini_batch(prompt, checked_movies, vibe_history, exclude_titles)
    
    if not batch_35:
        return jsonify({
            "status": "error",
            "message": f"AI Server busy ({err_msg}). Tap Send or Next again in 5 seconds."
        })

    first_5 = batch_35[:5]
    html_out = render_cards_html(first_5, checked_movies)

    return jsonify({
        "status": "success",
        "batch": batch_35,
        "data": html_out
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
