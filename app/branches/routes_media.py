# Branch: Universal Direct Trailer Resolver
import re
import time
import urllib.parse
import requests
from flask import Blueprint, request, redirect

media_bp = Blueprint("media", __name__)

_TRAILER_CACHE = {}
_CACHE_TTL = 60 * 60 * 12  # 12 hours in-memory cache

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


def _search_youtube_first_organic(query):
    try:
        r = requests.get(
            "https://www.youtube.com/results",
            params={"search_query": query},
            headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"},
            timeout=8,
        )
        if r.status_code == 200:
            # videoRenderer strictly matches organic search videos (skips adSlotRenderer / sponsored ads)
            organic_ids = re.findall(r'"videoRenderer":\{"videoId":"([a-zA-Z0-9_-]{11})"', r.text)
            if organic_ids:
                return organic_ids[0]
            # Fallback if YouTube changes JSON spacing
            any_ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', r.text)
            if any_ids:
                return any_ids[0]
    except Exception:
        pass
    return ""


def resolve_youtube_trailer(title, year=""):
    key = f"{title.lower()}|{year}"
    cached = _TRAILER_CACHE.get(key)
    if cached and (time.time() - cached["ts"] < _CACHE_TTL):
        return cached["vid"]

    # Try "<title> <year> trailer" (no "official" requirement so niche/older titles work)
    q1 = f"{title} {year} trailer".strip()
    vid = _search_youtube_first_organic(q1)

    # Fallback without year if nothing found
    if not vid and year:
        vid = _search_youtube_first_organic(f"{title} trailer".strip())

    if vid:
        _TRAILER_CACHE[key] = {"ts": time.time(), "vid": vid}
    return vid


@media_bp.route("/api/trailer", methods=["GET"])
def redirect_to_trailer():
    title = (request.args.get("title") or "").strip()
    year = (request.args.get("year") or "").strip()
    if not title:
        return redirect("https://www.youtube.com", code=302)

    vid = resolve_youtube_trailer(title, year)
    if vid:
        return redirect(f"https://www.youtube.com/watch?v={vid}", code=302)

    # Last-resort fallback so user is never stuck on a blank page
    q = urllib.parse.quote_plus(f"{title} {year} trailer".strip())
    return redirect(f"https://www.youtube.com/results?search_query={q}", code=302)
