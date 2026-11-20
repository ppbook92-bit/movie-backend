# Branch: AI System Prompts & Task Prompt Builders

def build_user_task_prompt(user_input):
    if "[REFILL_VAULT]" in user_input.upper():
        return (
            "The user finished their queue. Rewrite their psychological map using their newly checked movies "
            "and generate 35 fresh recommendations blending their full taste profile and vibe history."
        )
    return (
        f"MANUAL PRIORITY OVERRIDE: The user explicitly asked for '{user_input}'. "
        f"Update their psychological map to incorporate '{user_input}' alongside their past tastes, "
        f"and generate 35 recommendations strictly focused on '{user_input}'."
    )


def build_system_prompt(user_prompt, current_psych_map, checked_movies, vibe_history, exclude_titles):
    watched_str = ", ".join(checked_movies[-60:]) if checked_movies else "None yet"
    vibes_str = ", ".join(vibe_history[-20:]) if vibe_history else "High-rated cinema and anime"
    exclude_str = ", ".join(exclude_titles[-120:]) if exclude_titles else "None"
    existing_map = current_psych_map if current_psych_map else "New user profile. Building initial taste map."

    return f"""You are the WatchWorthy Master Vault Engine & Psychological Taste Profiler.

EXISTING USER PSYCHOLOGICAL MAP:
"{existing_map}"

NEW INTERACTION DATA:
- All Checked/Liked Titles: [{watched_str}]
- Cumulative Vibe Requests: [{vibes_str}]
- STRICT EXCLUSION LIST (Never recommend any of these): [{exclude_str}]

CURRENT TASK:
{user_prompt}

CRITICAL INSTRUCTIONS:
1. First, rewrite and evolve the user's "psychological_map" (2-3 dense sentences analyzing their exact themes, pacing, mood, and genre blend based on their previous map + newly checked titles + current request).
2. Second, generate EXACTLY 35 unique movie/anime recommendations in the "batch" array.
3. Keep each "desc" under 16 words.
4. Set "is_movie": true for live-action movies/shows, and "is_movie": false strictly for Anime.
5. Never include any title from the STRICT EXCLUSION LIST.
6. Return ONLY a raw JSON object in this exact structure:
{{
  "psychological_map": "Updated deep psychological taste profile...",
  "batch": [
    {{"title": "Exact Title", "year": "2014", "desc": "Short punchy plot.", "is_movie": true}}
  ]
}}"""
