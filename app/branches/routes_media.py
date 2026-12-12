# Branch: Universal Direct Trailer Resolver + Legal Where-to-Watch (JustWatch GraphQL)
import re
import time
import urllib.parse
import requests
from flask import Blueprint, request, jsonify, redirect

media_bp = Blueprint("media", __name__)

_MEDIA_CACHE = {}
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


def fetch_justwatch_offers(title, year="", country="IN"):
    gql_url = "https://apis.justwatch.com/graphql"
    query = """
    query GetSearchTitles($searchQuery: String!, $country: Country!, $language: Language!) {
      popularTitles(
        country: $country
        filter: { searchQuery: $searchQuery }
        first: 5
      ) {
        edges {
          node {
            objectType
            content(country: $country, language: $language) {
              title
              originalReleaseYear
            }
            offers(country: $country, platform: WEB) {
              monetizationType
              standardWebURL
              package {
                clearName
                shortName
              }
            }
          }
        }
      }
    }
    """
    payload = {
        "operationName": "GetSearchTitles",
        "variables": {"searchQuery": title, "country": country.upper(), "language": "en"},
        "query": query,
    }
    try:
        r = requests.post(
            gql_url,
            json=payload,
            headers={"User-Agent": UA, "Content-Type": "application/json"},
            timeout=8,
        )
        if r.status_code != 200:
            return {"free": [], "stream": [], "rent": [], "buy": []}
        data = r.json()
        edges = (((data or {}).get("data") or {}).get("popularTitles") or {}).get("edges") or []
        if not edges:
            return {"free": [], "stream": [], "rent": [], "buy": []}

        # Strict match: exact normalized title + year within +-1 (never guess a wrong movie)
        best_node = None
        norm_target = re.sub(r"[^a-z0-9]", "", title.lower())
        target_year = int(year) if str(year).isdigit() else None
        for edge in edges:
            node = edge.get("node") or {}
            content = node.get("content") or {}
            t = re.sub(r"[^a-z0-9]", "", str(content.get("title") or "").lower())
            y_raw = str(content.get("originalReleaseYear") or "")
            y_int = int(y_raw) if y_raw.isdigit() else None
            if t != norm_target:
                continue
            if target_year and y_int and abs(y_int - target_year) <= 1:
                best_node = node
                break
            elif not target_year:
                best_node = node
                break

        if not best_node:
            return {"free": [], "stream": [], "rent": [], "buy": []}

        offers = best_node.get("offers") or []
        seen = set()
        grouped = {"free": [], "stream": [], "rent": [], "buy": []}

        for off in offers:
            mtype = str(off.get("monetizationType") or "").upper()
            pkg = off.get("package") or {}
            name = str(pkg.get("clearName") or "").strip()
            url = str(off.get("standardWebURL") or "").strip()
            if not name or not url:
                continue

            if mtype in ("FREE", "ADS"):
                bucket = "free"
            elif mtype in ("FLATRATE", "CINEMA"):
                bucket = "stream"
            elif mtype == "RENT":
                bucket = "rent"
            elif mtype == "BUY":
                bucket = "buy"
            else:
                continue

            key = (bucket, name.lower())
            if key in seen:
                continue
            seen.add(key)
            grouped[bucket].append({"name": name, "url": url})

        return grouped
    except Exception:
        return {"free": [], "stream": [], "rent": [], "buy": []}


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


@media_bp.route("/api/media", methods=["GET"])
def get_media_info():
    title = (request.args.get("title") or "").strip()
    year = (request.args.get("year") or "").strip()
    country = (request.args.get("country") or "IN").strip().upper()[:2]
    need_trailer = (request.args.get("need_trailer") or "1").strip() != "0"

    if not title:
        return jsonify({"error": "Missing title"}), 400

    cache_key = f"{title.lower()}|{year}|{country}|{need_trailer}"
    cached = _MEDIA_CACHE.get(cache_key)
    if cached and (time.time() - cached["ts"] < _CACHE_TTL):
        return jsonify(cached["data"])

    trailer_id = resolve_youtube_trailer(title, year) if need_trailer else ""
    providers = fetch_justwatch_offers(title, year, country)

    used_country = country
    has_any = isinstance(providers, dict) and any(len(v) > 0 for v in providers.values())
    if not has_any and country != "US":
        us_providers = fetch_justwatch_offers(title, year, "US")
        if isinstance(us_providers, dict) and any(len(v) > 0 for v in us_providers.values()):
            providers = us_providers
            used_country = "US"

    result = {
        "title": title,
        "trailer_id": trailer_id,
        "country": used_country,
        "providers": providers if isinstance(providers, dict) else {"free": [], "stream": [], "rent": [], "buy": []},
    }
    _MEDIA_CACHE[cache_key] = {"ts": time.time(), "data": result}
    return jsonify(result)
