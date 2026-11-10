import os
import json
import urllib.request
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "online", "message": "WatchWorthy AI Backend is live!"})

@app.route("/api/subscribe", methods=["POST"])
def subscribe():
    return jsonify({"status": "success", "message": "Subscribed successfully"})

def call_gemini(user_prompt):
    # Fetch the key right when the request happens, and strip any accidental hidden spaces
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    
    if not api_key:
        return [{"title": "API Key Missing", "year": "Error", "desc": "GEMINI_API_KEY not found. Check Render Dashboard > Environment Variables.", "is_movie": True}]
    
    # The ultimate free tier cascade list - automatically shifts if one limits out
    free_models = [
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite"
    ]
    
    system_prompt = """You are a master movie and anime recommendation engine. 
    The user will ask for a vibe, genre, or similar movies.
    Return EXACTLY 5 unique recommendations in strict JSON format. 
    Never return a title you have already recommended.
    Format exactly like this:
    [
      {"title": "Movie Name", "year": "2014", "desc": "Short plot.", "is_movie": true},
      {"title": "Anime Name", "year": "2006", "desc": "Short plot.", "is_movie": false}
    ]
    Respond ONLY with the raw JSON array. No markdown, no backticks, no conversational text."""

    payload = {
        "contents": [{"parts": [{"text": f"{system_prompt}\n\nUser request: {user_prompt}"}]}]
    }
    
    data = json.dumps(payload).encode('utf-8')
    headers = {'Content-Type': 'application/json'}
    
    # Loop through the models. If one fails/limits out, instantly try the next.
    for model in free_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        req = urllib.request.Request(url, data=data, headers=headers)
        
        try:
            with urllib.request.urlopen(req) as response:
                result = json.loads(response.read().decode('utf-8'))
                text_response = result['candidates'][0]['content']['parts'][0]['text']
                # Clean up potential markdown formatting from Gemini
                clean_json = text_response.replace('```json', '').replace('```', '').strip()
                return json.loads(clean_json)
        except Exception as e:
            print(f"Model {model} failed: {e}. Switching to next backup...")
            continue
            
    # If every single free model is exhausted
    return [{"title": "AI Quota Exceeded", "year": "0000", "desc": "All AI servers are currently resting. Try again in a minute.", "is_movie": True}]

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_input = data.get("user_input", "").strip()
    checked_movies = data.get("checked_movies", [])

    # Dynamic prompts for the AI
    if "[NEXT_VAULT_PART]" in user_input.upper():
        prompt = "Give me 5 completely random, highly-rated underground movies or anime. Do not repeat any obvious ones."
    else:
        prompt = f"Give me 5 recommendations based on this exact request: {user_input}"

    recommendations = call_gemini(prompt)

    cards_html = ""
    for rec in recommendations:
        title = rec.get("title", "Unknown")
        year = rec.get("year", "N/A")
        desc = rec.get("desc", "No description provided.")
        is_movie = rec.get("is_movie", True)
        
        # Passes the strict data attribute for the frontend poster engine
        is_movie_str = "true" if is_movie else "false" 
        is_checked = title in checked_movies

        # Generates the reversed UI card (Poster/Checkbox on right, text on left)
        cards_html += f"""
        <div class="movie-card-label" data-ismovie="{is_movie_str}">
            <div class="poster-column">
                <input type="checkbox" class="watch-check" value="{title}" {"checked" if is_checked else ""}>
                <div class="poster-container"></div>
            </div>
            <div class="movie-text-content">
                <b>{title}</b> ({year}) - {desc}
            </div>
        </div>
        """

    response_html = f"""
    <div style="margin-bottom: 8px; font-weight: bold; color: #00ffcc;">Your Recommendations</div>
    {cards_html}
    <div style="margin-top: 10px; text-align: center;">
        <button class="action-btn" style="display:inline-block; background:#238636; color:white; border:none; padding:8px 16px; border-radius:6px; font-weight:bold; cursor:pointer;" onclick="requestNextVault()">Get Next Vault Drop</button>
    </div>
    """

    return jsonify({"status": "success", "data": response_html})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
