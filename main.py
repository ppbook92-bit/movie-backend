import os
from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai

app = Flask(__name__)
CORS(app) 

def get_ai_recommendations(prompt):
    raw_keys = os.getenv("GEMINI_KEYS", "")
    api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    
    if not api_keys:
        return "Error: No API keys found in Render environment."

    for key in api_keys:
        try:
            genai.configure(api_key=key)
            model = genai.GenerativeModel('gemini-2.5-flash') 
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            error_msg = str(e).lower()
            if "429" in error_msg or "quota" in error_msg or "exhausted" in error_msg:
                continue 
            else:
                return f"API Error: {str(e)}"
    
    return "Error: All available API keys have hit their rate limits."

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    
    license_key = data.get("license_key")
    if not license_key:
        return jsonify({"status": "error", "message": "License Key required."}), 401
        
    user_input = data.get("user_input", "")
    watched_movies = data.get("watched_movies", "")
    liked_traits = data.get("liked_traits", "")

    # Phase 1: Smart Name Check
    if not watched_movies:
        # Micro-check to see if they already mentioned a title
        check_prompt = f"Does the following text contain the specific name of a movie, anime, or TV show? Text: '{user_input}'. Reply ONLY with 'YES' or 'NO'."
        is_movie = get_ai_recommendations(check_prompt).strip().upper()
        
        if "YES" in is_movie:
            return jsonify({
                "status": "intercept", 
                "skip_to_step": 3, 
                "message": "I know that one. What specific vibe or aesthetic did you like about it?"
            })
        else:
            return jsonify({
                "status": "intercept", 
                "message": "Got it. What are some specific movies or series you've watched recently?"
            })
        
    # Phase 2: The Vibe Check
    if not liked_traits:
        return jsonify({
            "status": "intercept", 
            "message": "What specifically did you like about those?"
        })

    # Phase 3: The Super-Prompt
    super_prompt = f"""
    Act as an expert, underground anime and film curator. 
    The user is looking for: {user_input}
    They have already watched: {watched_movies if watched_movies else user_input}
    What they specifically liked about those is: {liked_traits}
    
    Based on this psychological profile, generate exactly 35 highly-specific movie or anime recommendations. 
    Do not include mainstream fluff. Return only the list of 35 titles with a 1-sentence punchy reason for each.
    Format with clean HTML <br> tags instead of markdown.
    """
    
    ai_response = get_ai_recommendations(super_prompt)
    
    return jsonify({
        "status": "success",
        "data": ai_response
    })

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
