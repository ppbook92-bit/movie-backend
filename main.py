import os
import json
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "online", "message": "WatchWorthy Backend is running!"})

@app.route("/api/subscribe", methods=["POST"])
def subscribe():
    data = request.get_json()
    license_key = data.get("license_key")
    subscription = data.get("subscription")
    return jsonify({"status": "success", "message": "Subscribed successfully"})

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_input = data.get("user_input", "").strip()
    license_key = data.get("license_key")
    checked_movies = data.get("checked_movies", [])

    # Dynamic recommendation generator based on user input
    recommendations = get_dynamic_recommendations(user_input)

    cards_html = ""
    for rec in recommendations:
        title = rec["title"]
        year = rec["year"]
        desc = rec["desc"]
        is_movie = rec.get("is_movie", True)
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
    <div style="margin-bottom: 8px; font-weight: bold; color: #00ffcc;">Your Recommendations</div>
    {cards_html}
    <div style="margin-top: 10px; text-align: center;">
        <button class="action-btn" style="display:inline-block; background:#238636; color:white; border:none; padding:8px 16px; border-radius:6px; font-weight:bold; cursor:pointer;" onclick="requestNextVault()">Get Next Vault Drop</button>
    </div>
    """

    return jsonify({
        "status": "success",
        "data": response_html
    })

def get_dynamic_recommendations(query):
    query_lower = query.lower()
    
    if "truman show" in query_lower:
        return [
            {
                "title": "The Truman Show",
                "year": "1998",
                "desc": "An insurance salesman discovers his entire life is actually a reality television show broadcast globally 24/7.",
                "is_movie": True
            },
            {
                "title": "The Matrix",
                "year": "1999",
                "desc": "A computer hacker learns about the true nature of his reality and his role in the war against its controllers.",
                "is_movie": True
            },
            {
                "title": "Dark City",
                "year": "1998",
                "desc": "A man struggles with memories of his past, including a wife he cannot remember, in a nocturnal city controlled by mysterious beings.",
                "is_movie": True
            },
            {
                "title": "Blade Runner 2049",
                "year": "2017",
                "desc": "A young blade runner's discovery of a long-buried secret leads him to track down former blade runner Rick Deckard.",
                "is_movie": True
            },
            {
                "title": "Inception",
                "year": "2010",
                "desc": "A thief who steals corporate secrets through the use of dream-sharing technology is given the inverse task of planting an idea.",
                "is_movie": True
            }
        ]
    elif "[next_vault_part]" in query_lower:
        return [
            {
                "title": "Eternal Sunshine of the Spotless Mind",
                "year": "2004",
                "desc": "When their relationship turns sour, a couple undergoes a medical procedure to have each other erased from their memories.",
                "is_movie": True
            },
            {
                "title": "Her",
                "year": "2013",
                "desc": "A lonely writer develops an unlikely relationship with an operating system designed to meet his every need.",
                "is_movie": True
            },
            {
                "title": "Ex Machina",
                "year": "2014",
                "desc": "A young programmer is selected to participate in a ground-breaking experiment in synthetic intelligence.",
                "is_movie": True
            },
            {
                "title": "Gattaca",
                "year": "1997",
                "desc": "A genetically inferior man assumes the identity of a superior one in order to pursue his lifetime dream of space travel.",
                "is_movie": True
            },
            {
                "title": "Arrival",
                "year": "2016",
                "desc": "A linguistics professor works with the military to communicate with alien lifeforms after twelve mysterious spacecraft appear around the world.",
                "is_movie": True
            }
        ]
    else:
        # Default tailored picks matching user vibe
        return [
            {
                "title": "Interstellar",
                "year": "2014",
                "desc": "A team of explorers travel through a wormhole in space in an attempt to ensure humanity's survival.",
                "is_movie": True
            },
            {
                "title": "Shutter Island",
                "year": "2010",
                "desc": "U.S. Marshal Edward Daniels investigates the disappearance of a murderer who escaped from a hospital for the criminally insane.",
                "is_movie": True
            },
            {
                "title": "Fight Club",
                "year": "1999",
                "desc": "An insomniac office worker and a devil-may-care soap maker form an underground fight club that evolves into something much more.",
                "is_movie": True
            },
            {
                "title": "Donnie Darko",
                "year": "2001",
                "desc": "A troubled teenager is plagued by visions of a large rabbit manipulatively pushing him to commit a series of crimes.",
                "is_movie": True
            },
            {
                "title": "Paprika",
                "year": "2006",
                "desc": "When a device that allows therapists to enter patients' dreams is stolen, a fearless detective and scientist infiltrate the dreamscape.",
                "is_movie": False
            }
        ]

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
