"""Compile shot descriptions using the bundled MiniMax H3 prompt guide."""

from __future__ import annotations

from .storybook_style import NEGATIVE_DIRECTION, STYLE_ID, STYLE_PRESETS, VISUAL_DIRECTION


def compile_prompt(shot: dict, character: dict, references: list[dict] | None = None,
                   supporting: list[dict] | None = None) -> str:
    """Build a visual prompt with explicit reference labels and exact dialogue.

    The compiler is local preparation, not MiniMax's hosted Context-IR.
    """
    references = references or []
    duration = int(shot.get("duration", 0))
    if not 4 <= duration <= 15:
        raise ValueError("H3 shots must be between 4 and 15 seconds.")
    for name in ("environment", "action", "emotion", "camera"):
        if not str(shot.get(name, "")).strip():
            raise ValueError(f"A shot needs {name}.")
    lighting = STYLE_PRESETS.get(shot.get("preset", "MORNING"), STYLE_PRESETS["MORNING"])
    identity = character.get("description", "")
    supporting_details = " ".join(f"{item['name']}: {item['description']}" for item in (supporting or []))
    dialogue = (shot.get("dialogue") or "").strip()
    dialogue_text = f" Monu (S1) says: <d>[Hindi] {dialogue}</d>" if dialogue else ""
    visual = (
        f"[Shot 1] Style {STYLE_ID}: {VISUAL_DIRECTION} {shot['environment']} {lighting} "
        f"Monu: {identity} {supporting_details} {shot['action']} {shot['emotion']} "
        f"{shot['camera']} The action develops continuously over {duration} seconds."
        f"{dialogue_text} {NEGATIVE_DIRECTION}"
    )
    image_refs = [r for r in references if r.get("role") == "reference_image"]
    other_refs = [r for r in references if r.get("role") in {"reference_video", "reference_audio"}]
    if image_refs or other_refs:
        definitions = []
        counts = {"image": 0, "video": 0, "audio": 0}
        for reference in references:
            kind = reference.get("kind")
            if kind not in counts:
                continue
            counts[kind] += 1
            label = {"image": "Picture", "video": "Video", "audio": "Audio"}[kind]
            purpose = reference.get("purpose") or "visual continuity"
            definitions.append(f"<{label} {counts[kind]}>: {purpose}.")
        prompt = (
            "subject_definitions:\n" + "\n".join(definitions)
            + "\n\nsummary: [reference generation] Create the described animated shot using the supplied references."
            + "\n\nretention_analysis: Preserve the referenced character identity, clothes, colours and relevant setting; do not independently redesign the character."
            + "\n\ndetailed_description: " + visual
        )
    else:
        roles = {r.get("role") for r in references}
        opening = ""
        if "first_frame" in roles and "last_frame" in roles:
            opening = f"Picture 1 aligns with 0.00 seconds; Picture 2 aligns with {duration:.2f} seconds.\n\n"
        elif "first_frame" in roles:
            opening = "At 0.00 seconds, <Picture 1> is fully referenced.\n\n"
        elif "last_frame" in roles:
            opening = f"<Picture 1> aligns with the {duration:.2f}-second end of the video.\n\n"
        prompt = opening + "integrated_multimodal_description: " + visual
    prompt += "\n\noverall_soundscape: Dialogue only when requested; no added background sound.\n\nnon_diegetic_music: None."
    if len(prompt) > 7000:
        raise ValueError("Compiled H3 prompt exceeds 7,000 characters.")
    return prompt
