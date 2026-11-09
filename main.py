from flask import Flask, request, jsonify
import os
import random
import google.generativeai as genai

app = Flask(__name__)

# Gives your Render Frontend permission to talk to this Backend
@app.after_request
def add_cors_headers(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
    response.headers.add('Access-Control-Allow-Methods', 'POST, OPTIONS')
    return response

# The Multi-Key Rotator
def get_gemini_model():
    # Pulls the "key1,key2" string you saved in Render's Environment
    raw_keys = os.environ.get("GEMINI_KEYS", "")
    keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    
    if not keys:
        return None
        
    # Randomly picks one key for this specific search
    active_key = random.choice(keys)
    genai.configure(api_key=active_key)
    return genai.GenerativeModel("gemini-2.5-flash")

@app.route('/')
def home():
    return "Movie Engine AI Brain is awake!"

@app.route('/chat', methods=['POST', 'OPTIONS'])
def chat():
    if request.method == 'OPTIONS':
        return jsonify({}), 200
        
    data = request.get_json(silent=True) or {}
    user_message = data.get("message", "")
    
    if not user_message:
        return jsonify({"reply": "Please tell me what you are in the mood for!"}), 400

    model = get_gemini_model()
    if not model:
        return jsonify({"reply": "Wiring Error: No AI keys found in Render environment."}), 500

    try:
        # The Curator Persona Prompt
        prompt = (
            "You are an expert, underground film and anime curator. "
            f"The user says: '{user_message}'. "
            "Give 2 precise, high-match recommendations. "
            "Keep the response punchy, formatted cleanly with HTML <br> tags for line breaks. Do not use markdown."
        )
        response = model.generate_content(prompt)
        return jsonify({"reply": response.text})
    except Exception as e:
        return jsonify({"reply": f"AI Engine Error: {str(e)}"}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
