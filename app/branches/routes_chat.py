# Branch: Recommendation Chat Endpoint
from flask import Blueprint, request, jsonify
from app.branches.prompts import build_user_task_prompt
from app.branches.ai_engine import call_gemini_engine
from app.branches.security import check_chat_security

chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json() or {}

    blocked = check_chat_security(request, data)
    if blocked:
        return blocked

    user_input = data.get("user_input", "").strip()
    current_psych_map = data.get("psychological_map", "")
    checked_movies = data.get("checked_movies", [])
    movie_notes = data.get("movie_notes", {})
    vibe_history = data.get("vibe_history", [])
    exclude_titles = data.get("exclude_titles", [])
    chat_history = data.get("chat_history", [])

    prompt = build_user_task_prompt(user_input)

    result, err_msg = call_gemini_engine(
        prompt,
        current_psych_map,
        checked_movies,
        vibe_history,
        exclude_titles,
        chat_history=chat_history,
        movie_notes=movie_notes
    )

    if not result:
        return jsonify({
            "status": "error",
            "message": f"AI Server busy ({err_msg}). Wait 10 seconds and tap again."
        })

    return jsonify({
        "status": "success",
        "psychological_map": result.get("psychological_map", current_psych_map),
        "batch": result.get("batch", [])
    })
