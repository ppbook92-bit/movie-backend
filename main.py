import os
import json
from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai
import firebase_admin
from firebase_admin import credentials, firestore

app = Flask(__name__)
CORS(app) 

# Initialize Firebase Admin using Render environment variable or default setup
if not firebase_admin._apps:
    # If you stored firebase credentials JSON as an environment variable, use it. Otherwise initialize default.
    firebase_admin.initialize_app()

db = firestore.client()

FREE_MODELS = [
    'gemini-3.5-flash-lite',
    'gemini-3.8-flash',
    'gemini-3.6-flash'
]

def call_gemini(prompt):
    raw_keys = os.getenv("GEMINI_KEYS", "")
    api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    if not api_keys: return "Error: No API keys found."

    for key in api_keys:
        genai.configure(api_key=key)
        for model_name in FREE_MODELS:
            try:
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(prompt)
                return response.text
            except Exception as e:
                if "429" in str(e) or "quota" in str(e).lower() or "404" in str(e):
                    continue
                else:
                    return f"API Error: {str(e)}"
    return "Error: Quota exceeded on all keys."

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    license_key = data.get("license_key")
    user_input = data.get("user_input")
    
    if not license_key or not user_input:
        return jsonify({"status": "error", "message": "License key and input required."}), 400

    # Reference user doc in Firestore
    user_ref = db.collection('users').document(license_key)
    user_doc = user_ref.get()
    
    user_data = user_doc.to_dict() if user_doc.exists() else {}
    psych_map = user_data.get("psychological_map", "New user. No psychological profile yet.")
    vault = user_data.get("movie_vault", [])
    current_part = user_data.get("current_part", 0)

    # If the user already has unwatched movies in their vault, serve the next part instantly!
    if vault and current_part < len(vault):
        batch_movies = vault[current_part]
        user_ref.update({"current_part": current_part + 1})
        
        # Format with HTML checkboxes
        formatted_html = f"<b>Batch {current_part + 1} of 7 (Movies {current_part*5 + 1} to {(current_part+1)*5}):</b><br><br>"
        for m in batch_movies:
            formatted_html += f"<label style='display:block; margin-bottom:10px;'><input type='checkbox' style='margin-right:10px;'> {m}</label>"
            
        return jsonify({
            "status": "success",
            "data": formatted_html,
            "psychological_map": psych_map
        })

    # Otherwise, update the Psychological Map using Gemini
    map_prompt = f"""
    You are the WatchWorthy Psychological Profiler.
    Current Psychological Map: {psych_map}
    New User Input: {user_input}
    
    Update and solidify the user's psychological map (genres, aesthetics, pacing preferences, emotional triggers, favorite tropes). Keep it concise, insightful, and structured.
    """
    updated_map = call_gemini(map_prompt)

    # Check if we have enough data to generate the 35 recommendations or if we need a follow-up question
    decision_prompt = f"""
    Psychological Profile: {updated_map}
    Latest User Input: {user_input}
    
    Rule 1: If the psychological profile is still too vague to target specific underground/niche films, output a single sharp conversational question to the user. Start your response with [QUESTION].
    Rule 2: If the psychological profile is solid, generate exactly 35 highly-specific recommendations. Start your response with [GENERATE_35]. List them 1 to 35 separated strictly by the ||| symbol. No intro text.
    """
    
    ai_output = call_gemini(decision_prompt)

    if "[QUESTION]" in ai_output:
        clean_question = ai_output.replace("[QUESTION]", "").strip()
        user_ref.set({
            "psychological_map": updated_map,
            "movie_vault": [],
            "current_part": 0
        }, merge=True)
        return jsonify({
            "status": "success",
            "data": clean_question,
            "psychological_map": updated_map
        })
    
    # If generating 35 movies, clean and chunk them into 7 parts of 5
    raw_movies_text = ai_output.replace("[GENERATE_35]", "").strip()
    raw_list = [m.strip() for m in raw_movies_text.split("|||") if m.strip()]
    
    # Ensure we have items, chunk into sets of 5
    chunks = [raw_list[i:i + 5] for i in range(0, len(raw_list), 5)]
    
    if not chunks:
        chunks = [["1. Placeholder Movie - Check back later"]]

    # Save vault to Firebase
    user_ref.set({
        "psychological_map": updated_map,
        "movie_vault": chunks,
        "current_part": 1
    }, merge=True)

    # Serve Part 1 immediately
    part_1 = chunks[0]
    formatted_html = f"<b>Batch 1 of 7 (Movies 1 to 5):</b><br><br>"
    for m in part_1:
        formatted_html += f"<label style='display:block; margin-bottom:10px;'><input type='checkbox' style='margin-right:10px;'> {m}</label>"

    return jsonify({
        "status": "success",
        "data": formatted_html,
        "psychological_map": updated_map
    })

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
