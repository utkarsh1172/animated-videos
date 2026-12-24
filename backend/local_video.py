"""Prepare a local visual prompt; this module does not generate video."""

from .storybook_style import NEGATIVE_DIRECTION, STYLE_ID, STYLE_PRESETS, VISUAL_DIRECTION


def compile_local_visual_prompt(shot: dict, character: dict, supporting: list[dict] | None = None) -> dict:
    duration = int(shot.get("duration", 0))
    if not 4 <= duration <= 15:
        raise ValueError("Shots must be between 4 and 15 seconds.")
    for name in ("environment", "action", "emotion", "camera"):
        if not str(shot.get(name, "")).strip():
            raise ValueError(f"A shot needs {name}.")
    other_characters = " ".join(f"{c['name']}: {c['description']}" for c in (supporting or []))
    lighting = STYLE_PRESETS.get(shot.get("preset", "MORNING"), STYLE_PRESETS["MORNING"])
    prompt = (f"Style {STYLE_ID}: {VISUAL_DIRECTION} Monu: {character['description']} "
              f"{other_characters} Setting: {shot['environment']} {lighting} "
              f"Action: {shot['action']} Expression: {shot['emotion']} Camera: {shot['camera']} "
              f"Maintain continuous natural movement for {duration} seconds.")
    if shot.get("dialogue", "").strip():
        prompt += f" Silent visible speaking action for later dialogue: {shot['dialogue'].strip()}"
    return {"prompt": prompt, "negative_prompt": NEGATIVE_DIRECTION.removeprefix("Avoid ").rstrip(".")}
