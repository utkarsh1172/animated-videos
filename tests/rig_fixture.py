"""Neutral geometric artwork for isolated renderer tests, never Monu artwork."""

import io
import json
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

from backend.rig_assets import REQUIRED


def neutral_rig_zip(path: Path):
    width, height = 128, 192
    pivots = {
        "torso": (64, 73), "head": (64, 70),
        "left_upper_arm": (52, 78), "left_forearm": (44, 105), "left_hand": (40, 130),
        "right_upper_arm": (76, 78), "right_forearm": (84, 105), "right_hand": (88, 130),
        "left_upper_leg": (57, 116), "left_lower_leg": (56, 145), "left_foot": (56, 175),
        "right_upper_leg": (71, 116), "right_lower_leg": (72, 145), "right_foot": (72, 175),
        "left_eye": (58, 53), "right_eye": (70, 53), "left_eyelid": (58, 53), "right_eyelid": (70, 53),
        "mouth_neutral": (64, 62), "mouth_happy": (64, 62), "mouth_concerned": (64, 62),
        "mouth_curious": (64, 62), "mouth_surprised": (64, 62),
        "mouth_speaking": (64, 62),
        "prop_windmill": (91, 130), "prop_windmill_wheel": (91, 101),
        "prop_cup": (91, 130), "prop_water": (93, 141),
    }
    regions = {
        "torso": (51, 72, 77, 117), "head": (45, 28, 83, 72),
        "left_upper_arm": (43, 77, 53, 108), "left_forearm": (37, 104, 47, 132), "left_hand": (36, 128, 45, 138),
        "right_upper_arm": (75, 77, 85, 108), "right_forearm": (81, 104, 91, 132), "right_hand": (83, 128, 92, 138),
        "left_upper_leg": (52, 114, 62, 147), "left_lower_leg": (52, 145, 61, 177), "left_foot": (50, 173, 64, 182),
        "right_upper_leg": (66, 114, 76, 147), "right_lower_leg": (67, 145, 76, 177), "right_foot": (66, 173, 81, 182),
        "left_eye": (56, 51, 60, 56), "right_eye": (68, 51, 72, 56),
        "left_eyelid": (55, 54, 61, 55), "right_eyelid": (67, 54, 73, 55),
        "mouth_neutral": (60, 62, 68, 63), "mouth_happy": (60, 61, 68, 64),
        "mouth_concerned": (61, 62, 67, 64), "mouth_curious": (62, 61, 66, 65),
        "mouth_surprised": (62, 60, 66, 66),
        "mouth_speaking": (61, 59, 67, 66),
        "prop_windmill": (90, 101, 92, 131), "prop_windmill_wheel": (84, 94, 98, 108),
        "prop_cup": (88, 130, 97, 139), "prop_water": (92, 139, 94, 151),
    }
    names = sorted(REQUIRED | {"mouth_speaking", "prop_windmill", "prop_windmill_wheel", "prop_cup", "prop_water"})
    manifest = {"version": 1, "canvas_width": width, "canvas_height": height, "facing": "right",
                "layers": {name: {"file": f"{name}.png", "pivot": list(pivots[name])} for name in names}}
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        for name in names:
            image = Image.new("RGBA", (width, height))
            draw = ImageDraw.Draw(image)
            color = (70, 72, 75, 255) if "eye" in name or "mouth" in name else (135, 135, 135, 255)
            draw.rectangle(regions[name], fill=color)
            out = io.BytesIO()
            image.save(out, "PNG")
            archive.writestr(f"{name}.png", out.getvalue())
    return manifest
