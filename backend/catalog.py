"""The editable starting point for the Monu series; designs require approval."""

import json
from pathlib import Path

from .storybook_style import STYLE_ID

ROOT = Path(__file__).resolve().parent.parent


def load_monu_character():
    """Read Monu's editable identity, keeping its approval state explicit."""
    data = json.loads((ROOT / "assets/characters/monu_v1/character.json").read_text(encoding="utf-8"))
    appearance = data["appearance"]
    palette = data["palette"]
    description = (
        f"A {appearance['age']}-year-old {appearance['nationality']} boy with "
        f"{appearance['face']}, {appearance['eyes']} eyes, {appearance['hair']}, "
        f"and a {appearance['complexion']} complexion. He wears an "
        f"{palette['t_shirt']} T-shirt, {palette['shorts']} shorts and "
        f"{palette['sneakers']} sneakers."
    )
    return {
        "id": data["id"], "name": data["name"], "description": description,
        "personality": ", ".join(data["personality"]),
        "reference": data["reference_sheet"] or "", "approved": data["approved"],
    }


def load_storybook_test_shot():
    """Use the editable shot file as the single source of test-scene details."""
    shot = json.loads((ROOT / "projects/storybook_test/shot.json").read_text(encoding="utf-8"))
    return {**shot, "duration": shot["duration_seconds"]}

CHARACTERS = [
    load_monu_character(),
    {"id": "sonu_v1", "name": "Sonu", "description": "Supporting character; design pending.", "personality": "", "reference": ""},
    {"id": "chutki_v1", "name": "Chutki", "description": "Supporting character; design pending.", "personality": "", "reference": ""},
    {"id": "mummy_v1", "name": "Mummy", "description": "Supporting character; design pending.", "personality": "", "reference": ""},
    {"id": "papa_v1", "name": "Papa", "description": "Supporting character; design pending.", "personality": "", "reference": ""},
    {"id": "dadi_v1", "name": "Dadi", "description": "Supporting character; design pending.", "personality": "", "reference": ""},
    {"id": "moti_v1", "name": "Moti", "description": "Monu's pet dog; design pending.", "personality": "", "reference": ""},
]

DEMO_PROJECT = {
    "title": "Monu aur Rahasyamayi Dabba",
    "idea": "Monu discovers a mysterious wooden box in his neighbourhood.",
    "genre": "Mystery",
    "language": "Hindi",
    "audience": "Family",
    "style": "Hand-painted Monu Storybook Universe",
    "style_id": STYLE_ID,
    "ratio": "16:9",
    "fps": 24,
    "synopsis": "मोनू को अपने मोहल्ले में एक रहस्यमयी लकड़ी का डिब्बा मिलता है।",
    "continuity": "The same peaceful Indian neighbourhood and tree; preserve Monu's approved face and clothing.",
}

DEMO_SHOTS = [
    {
        "title": "A morning walk",
        "duration": 10,
        "environment": "A beautiful Indian neighbourhood with a large roadside tree and warm morning sunlight.",
        "action": "Monu walks forward with natural alternating steps and gently swinging arms. Leaves move in a light breeze.",
        "emotion": "Cheerful and curious; he blinks and looks around.",
        "camera": "A smooth, slow tracking shot follows Monu at child height.",
        "dialogue": "",
        "preset": "MORNING",
    },
    {
        "title": "The mysterious box",
        "duration": 10,
        "environment": "The same neighbourhood and large tree, with a small wooden box beneath it.",
        "action": "Monu notices the box, stops, bends his knees, lifts it with both hands and studies it.",
        "emotion": "Curiosity grows on his face; his eyes follow the box.",
        "camera": "The camera gradually dollies closer from a medium shot to his face.",
        "dialogue": "",
        "preset": "MORNING",
    },
    {
        "title": "A golden surprise",
        "duration": 10,
        "environment": "Beneath the same tree, with the wooden box in Monu's hands.",
        "action": "The box trembles slightly. Monu looks surprised, speaks, then opens the lid as warm golden light falls on his face.",
        "emotion": "Surprise changes to wonder; his eyes widen and his hands hold the box steadily.",
        "camera": "A restrained close-up holds Monu and the box in frame.",
        "dialogue": "अरे! इसके अंदर क्या है?",
        "preset": "MORNING",
    },
]

