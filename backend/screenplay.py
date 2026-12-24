"""Shared validation for generated storyboards."""

from .storybook_style import STYLE_PRESETS


def validate_screenplay(result: dict, seconds: int, provider: str) -> dict:
    if not isinstance(result, dict) or not all(isinstance(result.get(k), str) for k in ("title", "synopsis", "continuity", "next_episode_hook")):
        raise ValueError(f"{provider} returned a screenplay without the required text fields.")
    shots = result.get("shots")
    if not isinstance(shots, list) or not shots or len(shots) > 225:
        raise ValueError(f"{provider} returned an invalid shot list.")
    for shot in shots:
        if not isinstance(shot, dict) or isinstance(shot.get("duration"), bool) or not isinstance(shot.get("duration"), int) or not 4 <= shot["duration"] <= 15:
            raise ValueError("Every generated shot must have an integer duration between 4 and 15 seconds.")
        if any(not isinstance(shot.get(k), str) or not shot[k].strip() for k in ("title", "environment", "action", "emotion", "camera")):
            raise ValueError("A generated shot is missing its action, environment, emotion or camera.")
        shot["dialogue"] = shot.get("dialogue") if isinstance(shot.get("dialogue"), str) else ""
        if shot.get("preset") not in STYLE_PRESETS:
            shot["preset"] = "MORNING"
    if sum(s["duration"] for s in shots) != seconds:
        raise ValueError("The generated shot durations do not add up to the requested episode length.")
    return result
