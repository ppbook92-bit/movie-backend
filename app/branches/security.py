# Branch: API Rate Limiting, Origin Guard & Payload Protection
import time
from collections import defaultdict
from flask import jsonify

# In-memory sliding window trackers (zero external DB cost)
_REQUEST_LOG = defaultdict(list)

# Limits per IP
COOLDOWN_SECONDS = 4       # Min seconds between back-to-back requests
MAX_PER_MINUTE = 6         # Max requests per 60 seconds
MAX_PER_DAY = 40           # Max requests per 24 hours
MAX_INPUT_CHARS = 300      # Cap user prompt length to protect token quota

# Allowed frontend origins (GitHub Pages + local dev)
ALLOWED_ORIGIN_PREFIXES = (
    "https://ppbook92-bit.github.io",
    "https://movie-frontend-main.pages.dev",
    "https://movie-frontend-1ab.pages.dev",
    "http://localhost",
    "http://127.0.0.1",
    "https://localhost",
)


def get_client_ip(req):
    forwarded = req.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return req.remote_addr or "unknown"


def check_chat_security(req, data):
    """
    Validates Origin, rate limits, and payload size before calling Gemini.
    Returns (None) if allowed, or a Flask (response, status_code) tuple if blocked.
    """
    # 1. Origin guard (blocks random third-party sites from leeching your API)
    origin = (req.headers.get("Origin") or "").strip()
    if origin and origin != "null":
        if not origin.startswith(ALLOWED_ORIGIN_PREFIXES):
            return jsonify({
                "status": "error",
                "message": "Unauthorized origin."
            }), 403

    # 2. Input size guard
    user_input = (data.get("user_input") or "").strip()
    if len(user_input) > MAX_INPUT_CHARS:
        return jsonify({
            "status": "error",
            "message": f"Keep your request under {MAX_INPUT_CHARS} characters."
        }), 400

    # 3. Sliding-window IP rate limiter
    ip = get_client_ip(req)
    now = time.time()
    timestamps = [t for t in _REQUEST_LOG[ip] if now - t < 86400]
    _REQUEST_LOG[ip] = timestamps

    if timestamps and (now - timestamps[-1]) < COOLDOWN_SECONDS:
        return jsonify({
            "status": "error",
            "message": "Slow down a bit—wait a few seconds before sending again."
        }), 429

    recent_minute = [t for t in timestamps if now - t < 60]
    if len(recent_minute) >= MAX_PER_MINUTE:
        return jsonify({
            "status": "error",
            "message": "Too many requests. Please wait a minute and try again."
        }), 429

    if len(timestamps) >= MAX_PER_DAY:
        return jsonify({
            "status": "error",
            "message": "Daily search limit reached. Come back tomorrow for fresh picks!"
        }), 429

    timestamps.append(now)
    return None
