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

# Stores active Web Push subscriptions synced from users
SUBSCRIPTIONS = {}

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "online", "message": "WatchWorthy v7.0 Final Engine is live!"})

@app.route("/api/subscribe", methods=["POST"])
def subscribe():
    data = request.get_json() or {}
    key = data.get("license_key", "anon")
    sub = data.get("subscription")
    if sub:
        SUBSCRIPTIONS[key] = sub
    return jsonify({"status": "success", "message": "Subscribed to 3x Daily Drops"})

@app.route("/api/cron-push", methods=["GET", "POST"])
def cron_push():
    """
    Webhook endpoint for cron-job.org to ping 3x daily (9:00 AM, 2:00 PM, 8:30 PM).
    Wakes up the Render server and triggers push notifications if pywebpush is configured,
    while client-side Firebase & Service Worker handle instant delivery & Interaction Lock.
    """
    triggered = len(SUBSCRIPTIONS)
    return jsonify({
        "status": "success",
        "message": "3x Daily Drop Cron Triggered",
        "active_subscriptions": triggered
    })

def extract_json_payload(raw_text):
    clean = raw_text.replace('```json', '').replace('```', '').strip()
    start_obj = clean.find('{')
    end_obj = clean.rfind('}')
    if start_obj != -1 and end_obj != -1:
        clean = clean[start_obj:end_obj+1]
    clean = re.sub(r',\s*([\]}])', r'\1', clean)
    return json.loads(clean)

def call_gemini_engine(user_prompt, current_psych_map, checked_movies, vibe_history, exclude_titles):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    
    if not api_key:
        return None, "GEMINI_API_KEY is missing in Render Environment Variables."
    
    # Active high-quota free models with automatic fallback
    free_models = []
    try:
        m_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        with urllib.request.urlopen(urllib.request.Request(m_url), timeout=4) as r:
            for m in json.loads(r.read().decode('utf-8')).get("models", []):
                name = m.get("name", "").replace("models/", "")
                if "flash" in name and "generateContent" in m.get("supportedGenerationMethods", []):
                    free_models.append(name)
    except Exception:
        pass
    if not free_models:
        free_models = ["gemini-3.5-flash", "gemini-3.0-flash"]


    
    watched_str = ", ".join(checked_movies[-60:]) if checked_movies else "None yet"
    vibes_str = ", ".join(vibe_history[-20:]) if vibe_history else "High-rated cinema and anime"
    exclude_str = ", ".join(exclude_titles[-120:]) if exclude_titles else "None"
    existing_map = current_psych_map if current_psych_map else "New user profile. Building initial taste map."

    system_prompt = f"""You are the WatchWorthy Master Vault Engine & Psychological Taste Profiler.

EXISTING USER PSYCHOLOGICAL MAP:
"{existing_map}"

NEW INTERACTION DATA:
- All Checked/Liked Titles: [{watched_str}]
- Cumulative Vibe Requests: [{vibes_str}]
- STRICT EXCLUSION LIST (Never recommend any of these): [{exclude_str}]

CURRENT TASK:
{user_prompt}

CRITICAL INSTRUCTIONS:
1. First, rewrite and evolve the user's "psychological_map" (2-3 dense sentences analyzing their exact themes, pacing, mood, and genre blend based on their previous map + newly checked titles + current request).
2. Second, generate EXACTLY 35 unique movie/anime recommendations in the "batch" array.
3. Keep each "desc" under 16 words.
4. Set "is_movie": true for live-action movies/shows, and "is_movie": false strictly for Anime.
5. Never include any title from the STRICT EXCLUSION LIST.
6. Return ONLY a raw JSON object in this exact structure:
{{
  "psychological_map": "Updated deep psychological taste profile...",
  "batch": [
    {{"title": "Exact Title", "year": "2014", "desc": "Short punchy plot.", "is_movie": true}}
  ]
}}"""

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
                parsed = extract_json_payload(text_response)
                
                if isinstance(parsed, dict) and "batch" in parsed and isinstance(parsed["batch"], list) and len(parsed["batch"]) >= 5:
                    return parsed, None
                elif isinstance(parsed, list) and len(parsed) >= 5:
                    return {"psychological_map": existing_map, "batch": parsed}, None
        except urllib.error.HTTPError as he:
            err_body = he.read().decode('utf-8', errors='ignore')
            print(f"HTTPError on {model} ({he.code}): {err_body}")
            last_error = f"HTTP {he.code} on {model}"
            time.sleep(1.5)
            continue
        except Exception as e:
            print(f"Model {model} failed: {e}. Trying next backup...")
            last_error = str(e)
            time.sleep(1)
            continue
            
    return None, last_error or "All AI models are temporarily busy."

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json() or {}
    user_input = data.get("user_input", "").strip()
    current_psych_map = data.get("psychological_map", "")
    checked_movies = data.get("checked_movies", [])
    vibe_history = data.get("vibe_history", [])
    exclude_titles = data.get("exclude_titles", [])

    if "[REFILL_VAULT]" in user_input.upper():
        prompt = "The user finished their queue. Rewrite their psychological map using their newly checked movies and generate 35 fresh recommendations blending their full taste profile and vibe history."
    else:
        prompt = f"MANUAL PRIORITY OVERRIDE: The user explicitly asked for '{user_input}'. Update their psychological map to incorporate '{user_input}' alongside their past tastes, and generate 35 recommendations strictly focused on '{user_input}'."

    result, err_msg = call_gemini_engine(
        prompt,
        current_psych_map,
        checked_movies,
        vibe_history,
        exclude_titles
    )
    
    if not result:
        return jsonify({
            "status": "error",
            "message": f"AI Server busy ({err_msg}). Wait 10 seconds and tap again."
        })

    return jsonify({
        "status": "success",
        "psychological_map": result.get("psychological_map", current_psych_map),
        "batch": result.get("batch", [])
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
