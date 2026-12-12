# Branch: Universal Watch Order & Start Guide Endpoint
import time
import requests
from flask import Blueprint, request, jsonify
from app.config import FREE_MODELS, load_api_keys
from app.branches.ai_engine import extract_json_payload

guide_bp = Blueprint("guide", __name__)

_GUIDE_CACHE = {}
_CACHE_TTL = 60 * 60 * 24 * 7  # 7 days in-memory


def generate_watch_order(title, year="", is_movie=False):
    api_keys = load_api_keys()
    if not api_keys:
        return None, "No GEMINI_API_KEY configured."

    kind = "movie" if is_movie else "anime/TV series"
    prompt = f"""You are an expert cinema & anime watch-order guide.
The user clicked on: "{title}" ({year or "unknown year"}, {kind}).

Return ONLY a valid JSON object (no markdown, no extra text) with this exact structure:
{{
  "is_standalone": true or false,
  "summary": "1 short sentence explaining where to start or if it is standalone.",
  "steps": [
    {{
      "order": 1,
      "title": "Exact Entry Title",
      "year": "YYYY",
      "tag": "Start Here" | "Main Story" | "Sequel" | "Prequel" | "Spin-off" | "Movie" | "Optional",
      "note": "Very short 5-10 word note"
    }}
  ]
}}

Rules:
- If "{title}" is a standalone movie or single-season show with no sequels/prequels/spin-offs, set "is_standalone": true and "steps": [].
- If it belongs to a franchise or has multiple seasons/movies/OVAs (like Full Metal Panic!, Fate, Evangelion, John Wick, etc.), set "is_standalone": false and list the recommended watch order in "steps" (max 8 most important entries, always with release year).
- Keep notes concise and beginner-friendly so anyone knows where to start and how to continue."""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900},
    }

    last_err = "Failed to generate guide."
    for model in FREE_MODELS:
        for key in api_keys:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            try:
                r = requests.post(url, json=payload, timeout=15)
                if r.status_code == 200:
                    data = r.json()
                    text = (
                        (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text")
                        or ""
                    )
                    parsed = extract_json_payload(text)
                    if isinstance(parsed, dict) and "is_standalone" in parsed:
                        return parsed, None
                else:
                    last_err = f"HTTP {r.status_code}"
            except Exception as e:
                last_err = str(e)
    return None, last_err


@guide_bp.route("/api/watch-order", methods=["GET"])
def get_watch_order():
    title = (request.args.get("title") or "").strip()
    year = (request.args.get("year") or "").strip()
    is_movie = (request.args.get("is_movie") or "0").strip().lower() in ("1", "true", "yes")

    if not title:
        return jsonify({"error": "Missing title"}), 400

    cache_key = f"{title.lower()}|{year}|{is_movie}"
    cached = _GUIDE_CACHE.get(cache_key)
    if cached and (time.time() - cached["ts"] < _CACHE_TTL):
        return jsonify(cached["data"])

    guide, err = generate_watch_order(title, year, is_movie)
    if not guide:
        return jsonify({"error": err or "Could not generate watch order"}), 502

    _GUIDE_CACHE[cache_key] = {"ts": time.time(), "data": guide}
    return jsonify(guide)
