from flask import Flask, request, jsonify
import os

app = Flask(__name__)

firebase_keys = {
    "apiKey": "AIzaSyBP3E9bEJjGy0lmUZa6WaQc3qFATq-rRXM",
    "authDomain": "otakupulse-db.firebaseapp.com",
    "projectId": "otakupulse-db",
    "storageBucket": "otakupulse-db.firebasestorage.app",
    "messagingSenderId": "4645620587",
    "appId": "1:4645620587:web:753c80e920286f1adada2e"
}

# Gives Vercel permission to talk to Render without extra packages
@app.after_request
def add_cors_headers(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
    response.headers.add('Access-Control-Allow-Methods', 'POST, OPTIONS')
    return response

@app.route('/')
def home():
    return "Movie Engine is awake and Firebase keys are locked in!"

@app.route('/chat', methods=['POST', 'OPTIONS'])
def chat():
    if request.method == 'OPTIONS':
        return jsonify({}), 200
        
    data = request.get_json(silent=True) or {}
    user_message = data.get("message", "")
    
    return jsonify({
        "reply": f"Bridge Connected! Your Render server received: '{user_message}'"
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
