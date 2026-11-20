import os

# Exact 9 environment variable names stored in Render
ENV_KEY_NAMES = [
    "GEMINI_API_KEY",
    "GEMINI_API_KEY1",
    "GEMINI_API_KEY2",
    "GEMINI_API_KEY3",
    "GEMINI_API_KEY4",
    "GEMINI_API_KEY5",
    "GEMINI_API_KEY6",
    "GEMINI_API_KEY7",
    "GEMINI_API_KEY8"
]

# All 6 free-tier models in order of priority
FREE_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemma-4-31b-it",
    "gemma-4-26b-a4b-it"
]

PORT = int(os.environ.get("PORT", 10000))


def load_api_keys():
    keys = []
    for name in ENV_KEY_NAMES:
        val = os.environ.get(name, "").strip()
        if val:
            keys.append(val)
    return keys
