import os
import json
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# In-memory vault / chat database simulation (or connect to your database of choice)
# Keeping it lightweight and serverless-friendly for your $0 setup.

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "online", "message": "WatchWorthy Backend is running!"})

@app.route("/api/subscribe", methods=["POST"])
def subscribe():
    data = request.get_json()
    license_key = data.get("license_key")
    subscription = data.get("subscription")
    # Here you would store push notification subscriptions securely
    return jsonify({"status": "success", "message": "Subscribed successfully"})

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_input = data.get("user_input", "").strip()
    license_key = data.get("license_key")
    checked_movies = data.get("checked_movies", [])

    # Example vault generation logic for recommendations
    # This renders the cards with the new layout: Checkbox stacked on top of poster on the right, text on the left.
    
    if "[NEXT_VAULT_PART]" in user_input:
        # Generate next batch or handle vault progression
        recommendations = get_mock_recommendations("next batch")
    else:
        recommendations = get_mock_recommendations(user_input)

    cards_html = ""
    for rec in recommendations:
        title = rec["title"]
        year = rec["year"]
        desc = rec["desc"]
        is_movie = rec.get("is_movie", False)
        tag_attr = "[Movie]" if is_movie else "[Anime]"
        is_checked = title in checked_movies

        cards_html += f"""
        <div class="movie-card-label">
            <div class="poster-column">
                <input type="checkbox" class="watch-check" value="{title}" {"checked" if is_checked else ""}>
                <div class="poster-container"></div>
            </div>
            <div class="movie-text-content">
                <span style="display:none;">{tag_attr}</span>
                <b>{title}</b> ({year}) - {desc}
            </div>
        </div>
        """

    response_html = f"""
    <div style="margin-bottom: 10px;"><b>Your Daily Drop (5 Picks)</b></div>
    {cards_html}
    <div style="margin-top: 12px;">
        <button class="action-btn" style="display:inline-block;" onclick="requestNextVault()">Get Next Vault Drop</button>
    </div>
    """

    return jsonify({
        "status": "success",
        "data": response_html
    })

def get_mock_recommendations(query):
    # Dummy structural generator simulating AI responses matching user requests
    return [
        {
            "title": "Saekano: How to Raise a Boring Girlfriend",
            "year": "2015",
            "desc": "A meta-comedic dive into otaku culture, high school creative projects, and visual novel game development.",
            "is_movie": False
        },
        {
            "title": "Whisper of the Heart",
            "year": "1995",
            "desc": "A heartwarming Studio Ghibli classic about youthful ambition, storytelling, and first love.",
            "is_movie": True
        },
        {
            "title": "Texhnolyze",
            "year": "2003",
            "desc": "An oppressive, brutalist underground city serves as the backdrop for a grim existential collapse.",
            "is_movie": False
        },
        {
            "title": "Ghost in the Shell",
            "year": "1995",
            "desc": "A cyber-security cyberpunk masterpiece exploring consciousness, identity, and ghost-line networks.",
            "is_movie": True
        },
        {
            "title": "Wotakoi: Love is Hard for Otaku",
            "year": "2018",
            "desc": "A refreshing romantic comedy about office workers balancing professional careers and nerdy hobbies.",
            "is_movie": False
        }
    ]

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
