import os
from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai

app = Flask(__name__)
CORS(app) 

# Ordered for maximum speed first (Lite has 0 thinking delay = ~2 sec response)
FREE_MODELS = [
    'gemini-3.5-flash-lite',
    'gemini-3.8-flash',
    'gemini-3.6-flash'
]

def get_ai_recommendations(conversation_history):
    raw_keys = os.getenv("GEMINI_KEYS", "")
    api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    if not api_keys: 
        return "Error: No API keys found in Render environment."

    super_prompt = f"""
    You are the WatchWorthy Curator. Read the conversation history below:
    
    {conversation_history}
    
    Rule 1: If the user only gave a vague request (e.g., "suggest anime"), ask what they watched recently. If they already named a movie/anime but didn't explain what vibe they liked, ask ONE short question about what specific vibe or aesthetic they liked about it. Do NOT generate movies yet.
    Rule 2: If the user HAS provided both a movie/show reference AND the vibe/aesthetic they want, IMMEDIATELY generate exactly 35 highly-specific, non-mainstream recommendations.
    Rule 3: CRITICAL FORMAT FOR THE 35 MOVIES: When generating the 35 recommendations, start your response with the exact tag [BATCH_35] on the very first line. Do NOT write any intro or outro text. List each recommendation numbered 1 to 35 with a 1-sentence punchy reason, separated by the exact symbol ||| between each item.
    Example format:
    [BATCH_35]
    1. <b>Title (Year)</b> - One sentence reason.|||2. <b>Title (Year)</b> - One sentence reason.|||3. <b>Title (Year)</b> - One sentence reason.
    """

    last_error = ""
    for key in api_keys:
        genai.configure(api_key=key)
        for model_name in FREE_MODELS:
            try:
                model = genai.GenerativeModel(model_name) 
                response = model.generate_content(super_prompt)
                return response.text
            except Exception as e:
                last_error = str(e)
                if "429" in last_error or "quota" in last_error.lower() or "404" in last_error:
                    continue
                else:
                    return f"API Error: {last_error}"
            
    return f"Error: All free models/keys exhausted. Last error: {last_error}"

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
