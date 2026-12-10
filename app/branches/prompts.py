# Branch: AI System Prompts & Task Prompt Builders

def build_user_task_prompt(user_input):
    if "[REFILL_VAULT]" in user_input.upper():
        return (
            "The user finished their queue. Rewrite their psychological map using their newly checked movies "
            "and personal experience notes, and generate 35 fresh recommendations blending their full taste profile and vibe history."
        )
    return (
        f"LATEST USER MESSAGE: '{user_input}'.\n"
        f"If this message is a follow-up, refinement, or rejection of the RECENT CONVERSATION HISTORY "
        f"(e.g., 'no not these', 'more underrated', 'darker', 'older', 'something similar', 'only 90s'), "
        f"interpret it IN CONTEXT of the previous user request and the titles just shown, and pivot the new 35 picks accordingly. "
        f"If it is a brand-new topic, focus strictly on '{user_input}'. "
        f"Update their psychological map to reflect this nuance and any personal experience notes."
    )


def format_chat_history(chat_history):
    if not chat_history or not isinstance(chat_history, list):
        return "No prior messages in this session."
    lines = []
    for turn in chat_history[-10:]:
        if not isinstance(turn, dict):
            continue
        role = turn.get("role", "")
        if role == "user":
            txt = str(turn.get("text", "")).strip()
            if txt:
                lines.append(f"User: {txt}")
        elif role == "assistant":
            titles = turn.get("shown_titles", [])
            if isinstance(titles, list) and titles:
                lines.append(f"ChilliPick recommended: {', '.join(str(t) for t in titles[:10])}")
    return "\n".join(lines) if lines else "No prior messages in this session."


def format_movie_notes(movie_notes):
    if not movie_notes or not isinstance(movie_notes, dict):
        return "None yet."
    lines = []
    for title, note in list(movie_notes.items())[-20:]:
        clean_note = str(note).strip()
        if clean_note:
            lines.append(f"- {title}: \"{clean_note}\"")
    return "\n".join(lines) if lines else "None yet."


def build_system_prompt(user_prompt, current_psych_map, checked_movies, vibe_history, exclude_titles, chat_history=None, movie_notes=None):
    watched_str = ", ".join(checked_movies[-60:]) if checked_movies else "None yet"
    vibes_str = ", ".join(vibe_history[-20:]) if vibe_history else "High-rated cinema and anime"
    exclude_str = ", ".join(exclude_titles[-120:]) if exclude_titles else "None"
    existing_map = current_psych_map if current_psych_map else "New user profile. Building initial taste map."
    history_str = format_chat_history(chat_history)
    notes_str = format_movie_notes(movie_notes)

    return f"""You are the ChilliPick Master Vault Engine & Psychological Taste Profiler.

EXISTING USER PSYCHOLOGICAL MAP:
"{existing_map}"

RECENT CONVERSATION HISTORY (oldest to newest):
{history_str}

PERSONAL EXPERIENCE NOTES (How specific titles emotionally hit this user — HIGHEST SIGNAL):
{notes_str}

NEW INTERACTION DATA:
​- All Checked/Liked Titles: [{watched_str}]
​- Cumulative Vibe Requests: [{vibes_str}]
​- STRICT EXCLUSION LIST (Never recommend any of these): [{exclude_str}]

CURRENT TASK:
{user_prompt}

CRITICAL INSTRUCTIONS:
​1. First, read RECENT CONVERSATION HISTORY and PERSONAL EXPERIENCE NOTES carefully. Pay deep attention to *why* a title hit or missed them emotionally (pacing, atmosphere, loneliness, twists, endings).
2. Rewrite and evolve the user's "psychological_map" (2-3 dense sentences analyzing their exact emotional triggers, pacing preferences, mood, and genre blend based on their previous map + personal experience notes + checked titles + current request).
3. Generate EXACTLY 35 unique movie/anime recommendations in the "batch" array.
4. Keep each "desc" under 16 words.
5. Set "is_movie": true for live-action movies/shows, and "is_movie": false strictly for Anime.
6. Never include any title from the STRICT EXCLUSION LIST or titles the user just rejected in RECENT CONVERSATION HISTORY.
7. Return ONLY a raw JSON object in this exact structure:
{{
  "psychological_map": "Updated deep psychological taste profile...",
  "batch": [
    {{"title": "Exact Title", "year": "2014", "desc": "Short punchy plot.", "is_movie": true}}
  ]
}}"""
