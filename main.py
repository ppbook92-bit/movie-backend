import os
from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai

app = Flask(__name__)
CORS(app) 

def get_ai_recommendations(prompt):
    raw_keys = os.getenv("GEMINI_KEYS", "")
    api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    if not api_keys: return "Error: No API keys found."

    for key in api_keys:
        try:
            genai.configure(api_key=key)
            # Updated to Google's supported model to fix the 404 error
            model = genai.GenerativeModel('gemini-1.5-flash') 
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            # If quota is exceeded, jump to the next API key
            if "429" in str(e) or "quota" in str(e).lower(): continue 
            else: return f"API Error: {str(e)}"
            
    return "Error: Rate limits hit on all keys."

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    if not data.get("license_key"): return jsonify({"status": "error", "message": "Key required."}), 401
        
    user_input = data.get("user_input", "")
    watched_movies = data.get("watched_movies", "")
    liked_traits = data.get("liked_traits", "")

    # Phase 1: Bulletproof Name Check
    if not watched_movies:
        check_prompt = f"You are a boolean classifier. Does this text mention a specific movie, anime, or show title? Text: '{user_input}'. Output exactly one word: YES or NO."
        is_movie = get_ai_recommendations(check_prompt).strip().upper()
        
        # If it says YES or if the user typed a long descriptive sentence, skip Question 1
        if "YES" in is_movie or len(user_input.split()) > 6:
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
            "message": "What specifically did you like about it?"
        })

    # Phase 3: The Super-Prompt
    super_prompt = f"""
    Act as an expert, underground anime and film curator. 
    The user wants: {user_input}
    They watched: {watched_movies if watched_movies else user_input}
    They liked: {liked_traits}
    Generate exactly 35 highly-specific recommendations. 
    Return only the list of 35 titles with a 1-sentence punchy reason for each. Format with clean HTML <br> tags.
    """
    
    ai_response = get_ai_recommendations(super_prompt)
    return jsonify({"status": "success", "data": ai_response})

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
