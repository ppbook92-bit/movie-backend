# Branch: Universal Watch Order & Start Guide Endpoint (v2 Clean Lineup)
import requests
from flask import Blueprint, request, jsonify
from app.config import FREE_MODELS, load_api_keys
from app.branches.ai_engine import extract_json_payload

guide_bp = Blueprint("guide", __name__)

def generate_watch_order_batch(items):
    api_keys = load_api_keys()
    if not api_keys:
        return None, "No GEMINI_API_KEY configured."
    lines = []
    for it in items:
        k = "movie" if it.get("is_movie") else "series/anime"
        lines.append(f"{it['id']} => {it['title']} ({it.get('year') or '?'}, {k})")
    prompt = (
        "You are a cinema and anime watch-order database. Return ONLY a valid JSON object (no markdown, no extra text) mapping each exact input ID to its watch order. "
        "Rules: 1) If standalone movie or single-season show with no sequels/prequels, map ID to 0. "
        "2) If part of a series/franchise, map ID to a list of [Title, Year] pairs in watch order from part 1 to last. "
        "3) Include EVERY input ID in the JSON. No notes, no tags, no summaries. Input list:" + chr(10) + chr(10).join(lines)
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 4096},
    }
    last_err = "Batch failed."
    for model in FREE_MODELS:
        for key in api_keys:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            try:
                r = requests.post(url, json=payload, timeout=35)
                if r.status_code == 200:
                    data = r.json()
                    text = ((((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text") or "")
                    parsed = extract_json_payload(text)
                    if isinstance(parsed, dict) and len(parsed) > 0:
                        return parsed, None
                else:
                    last_err = f"HTTP {r.status_code}"
            except Exception as e:
                last_err = str(e)
    return None, last_err


@guide_bp.route("/api/watch-order-batch", methods=["POST"])
def post_watch_order_batch():
    body = request.get_json(silent=True) or {}
    items = body.get("items") or []
    if not isinstance(items, list) or not items:
        return jsonify({"error": "Missing items"}), 400
    res, err = generate_watch_order_batch(items[:50])
    if not res:
        return jsonify({"error": err or "Batch failed"}), 502
    return jsonify(res)