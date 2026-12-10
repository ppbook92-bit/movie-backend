# Branch: Gemini AI Engine & Smart Key/Model Rotation Loop
import json
import time
import re
import urllib.request
import urllib.error

from app.config import FREE_MODELS, load_api_keys
from app.branches.prompts import build_system_prompt

# Smart Memory Pointers (remembers current active Key and Model across requests)
CURRENT_KEY_INDEX = 0
CURRENT_MODEL_INDEX = 0
LAST_RESET_DAY = int(time.time() // 86400)


def extract_json_payload(raw_text):
    clean = raw_text.replace('```json', '').replace('```', '').strip()
    start_obj = clean.find('{')
    end_obj = clean.rfind('}')
    if start_obj != -1 and end_obj != -1:
        clean = clean[start_obj:end_obj+1]
    clean = re.sub(r',\s*([\]}])', r'\1', clean)
    return json.loads(clean)


def call_gemini_engine(user_prompt, current_psych_map, checked_movies, vibe_history, exclude_titles, chat_history=None, movie_notes=None):
    global CURRENT_KEY_INDEX, CURRENT_MODEL_INDEX, LAST_RESET_DAY

    # Reset pointers back to Key 0, Model 0 once a new 24-hour day starts
    today = int(time.time() // 86400)
    if today != LAST_RESET_DAY:
        CURRENT_KEY_INDEX = 0
        CURRENT_MODEL_INDEX = 0
        LAST_RESET_DAY = today

    api_keys = load_api_keys()
    if not api_keys:
        return None, "No GEMINI_API_KEY variables found in Render Environment Variables."

    system_prompt = build_system_prompt(
        user_prompt,
        current_psych_map,
        checked_movies,
        vibe_history,
        exclude_titles,
        chat_history=chat_history,
        movie_notes=movie_notes
    )

    headers = {'Content-Type': 'application/json'}
    last_error = ""

    total_keys = len(api_keys)
    total_models = len(FREE_MODELS)
    max_attempts = total_keys * total_models

    for _ in range(max_attempts):
        # Keep pointers inside valid bounds
        if CURRENT_KEY_INDEX >= total_keys:
            CURRENT_KEY_INDEX = 0
        if CURRENT_MODEL_INDEX >= total_models:
            CURRENT_MODEL_INDEX = 0

        active_key = api_keys[CURRENT_KEY_INDEX]
        active_model = FREE_MODELS[CURRENT_MODEL_INDEX]

        # Gemini models support strict JSON mimeType; Gemma models require plain generationConfig
        if active_model.startswith("gemini"):
            gen_config = {
                "temperature": 0.8,
                "responseMimeType": "application/json"
            }
        else:
            gen_config = {
                "temperature": 0.8
            }

        payload = {
            "contents": [{"parts": [{"text": system_prompt}]}],
            "generationConfig": gen_config
        }
        data = json.dumps(payload).encode('utf-8')
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{active_model}:generateContent?key={active_key}"
        req = urllib.request.Request(url, data=data, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=35) as response:
                result = json.loads(response.read().decode('utf-8'))
                text_response = result['candidates'][0]['content']['parts'][0]['text']
                parsed = extract_json_payload(text_response)

                existing_map = current_psych_map if current_psych_map else "New user profile. Building initial taste map."
                if isinstance(parsed, dict) and "batch" in parsed and isinstance(parsed["batch"], list) and len(parsed["batch"]) >= 5:
                    return parsed, None
                elif isinstance(parsed, list) and len(parsed) >= 5:
                    return {"psychological_map": existing_map, "batch": parsed}, None
                else:
                    raise ValueError("Invalid JSON batch structure returned")

        except urllib.error.HTTPError as he:
            err_body = he.read().decode('utf-8', errors='ignore')
            print(f"[Key #{CURRENT_KEY_INDEX} | {active_model}] HTTPError ({he.code}): {err_body}")
            last_error = f"HTTP {he.code} on {active_model} (Key #{CURRENT_KEY_INDEX})"
        except Exception as e:
            print(f"[Key #{CURRENT_KEY_INDEX} | {active_model}] Failed: {e}. Shifting pointer...")
            last_error = str(e)

        # Shift pointer to the NEXT model on the SAME key; if all models on this key are exhausted, shift to the NEXT key
        CURRENT_MODEL_INDEX += 1
        if CURRENT_MODEL_INDEX >= total_models:
            CURRENT_MODEL_INDEX = 0
            CURRENT_KEY_INDEX = (CURRENT_KEY_INDEX + 1) % total_keys

        time.sleep(0.4)

    return None, last_error or "All 9 keys and free AI models are temporarily exhausted."
