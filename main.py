import os
from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai

app = Flask(__name__)
CORS(app) 

def get_working_model():
    """Finds the exact model name supported by your API key automatically."""
    try:
        available = [
            m.name for m in genai.list_models() 
            if 'generateContent' in m.supported_generation_methods
        ]
        # Prefer flash models first for speed and quota
        for m in available:
            if 'flash' in m.lower():
                return m
        # Fallback to the first available text model
        if available:
            return available[0]
    except Exception:
        pass
    return 'models/gemini-3.8-flash'

def get_ai_recommendations(conversation_history):
    raw_keys = os.getenv("GEMINI_KEYS", "")
    api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    if not api_keys: 
        return "Error: No API keys found."

    super_prompt = f"""
    You are the WatchWorthy Curator. Read the conversation history below:
    
    {conversation_history}
    
    Rule 1: If the user's latest message is vague (e.g., "suggest movies"), ask exactly ONE natural conversational question to find out what they watched recently or what vibe they want. Do NOT generate movies yet.
    Rule 2: If the user HAS provided enough detail (e.g., they named specific movies/shows they like and the vibe they want), IMMEDIATELY generate exactly 35 highly-specific recommendations.
    Rule 3: If you are generating the 35 movies, do NOT output introductory text. Just output the 35 titles with a 1-sentence punchy reason for each, formatted cleanly with HTML <br> tags.
    """

    for key in api_keys:
        try:
            genai.configure(api_key=key)
            model_name = get_working_model()
            model = genai.GenerativeModel(model_name) 
            response = model.generate_content(super_prompt)
            return response.text
        except Exception as e:
            if "429" in str(e) or "quota" in str(e).lower(): 
                continue 
            else: 
                return f"API Error: {str(e)}"
            
    return "Error: Rate limits hit on all keys."

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    if not data.get("license_key"): 
        return jsonify({"status": "error", "message": "Key required."}), 401
        
    chat_history = data.get("chat_history", "")
    ai_response = get_ai_recommendations(chat_history)
    return jsonify({"status": "success", "data": ai_response})

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
