import os
from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai

app = Flask(__name__)
# Allows your static frontend to talk to this backend without getting blocked
CORS(app) 

def get_ai_recommendations(prompt):
    # 1. Grab all keys from Render environment and split them by comma
    # You can format your Render variable like this: key1,key2,key3
    raw_keys = os.getenv("GEMINI_KEYS", "")
    api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    
    if not api_keys:
        return "Error: No API keys found in Render environment."

    # 2. Multi-Key Rotation: Try each key until one works
    for key in api_keys:
        try:
            genai.configure(api_key=key)
            # Enforcing Gemini 2.5 Flash as requested
            model = genai.GenerativeModel('gemini-2.5-flash') 
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            error_msg = str(e).lower()
            # If it's a quota/rate limit error (429), skip to the next key
            if "429" in error_msg or "quota" in error_msg or "exhausted" in error_msg:
                print(f"Key starting with {key[:4]} exhausted. Rotating to next...")
                continue 
            else:
                # If it's a different error (like a bad prompt), stop and report it
                return f"API Error: {str(e)}"
    
    return "Error: All available API keys have hit their rate limits."

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    
    # 1. The Gate: License Key Check (Basic structure for V1)
    license_key = data.get("license_key")
    if not license_key:
        return jsonify({"status": "error", "message": "License Key required."}), 401
        
    # 2. The Interception Funnel
    user_input = data.get("user_input", "")
    watched_movies = data.get("watched_movies", "")
    liked_traits = data.get("liked_traits", "")

    # Phase 1: The Name Check
    if not watched_movies:
        return jsonify({
            "status": "intercept", 
            "message": "What movies or series have you watched?"
        })
        
    # Phase 2: The Vibe Check
    if not liked_traits:
        return jsonify({
            "status": "intercept", 
            "message": "Is there anything specific you like about them that you are trying to find?"
        })

    # Phase 3: The Super-Prompt (Only fires when all info is gathered)
    super_prompt = f"""
    Act as an expert, underground anime and film curator. 
    The user is looking for: {user_input}
    They have already watched and enjoyed: {watched_movies}
    What they specifically liked about those is: {liked_traits}
    
    Based on this psychological profile, generate exactly 35 highly-specific movie or anime recommendations. 
    Do not include mainstream fluff. Return only the list of 35 titles with a 1-sentence punchy reason for each.
    """
    
    # 3. Trigger the rotating AI brain
    ai_response = get_ai_recommendations(super_prompt)
    
    return jsonify({
        "status": "success",
        "data": ai_response
    })

# Render requires binding to 0.0.0.0 and dynamically assigning the port
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
