"""Validate a user-supplied, layered PNG rig without executing its contents."""

from __future__ import annotations

import io
import json
import stat
import zipfile
from pathlib import Path, PurePosixPath
from typing import Literal

from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

PARENTS = {
    "torso": None, "head": "torso",
    "left_upper_arm": "torso", "left_forearm": "left_upper_arm", "left_hand": "left_forearm",
    "right_upper_arm": "torso", "right_forearm": "right_upper_arm", "right_hand": "right_forearm",
    "left_upper_leg": "torso", "left_lower_leg": "left_upper_leg", "left_foot": "left_lower_leg",
    "right_upper_leg": "torso", "right_lower_leg": "right_upper_leg", "right_foot": "right_lower_leg",
    "left_eye": "head", "right_eye": "head", "left_eyelid": "head", "right_eyelid": "head",
    "mouth_neutral": "head", "mouth_happy": "head", "mouth_concerned": "head",
    "mouth_curious": "head", "mouth_surprised": "head",
    "mouth_laughing": "head", "mouth_sad": "head", "mouth_worried": "head", "mouth_crying": "head",
    "mouth_angry": "head", "mouth_scared": "head", "mouth_excited": "head",
    "mouth_confused": "head", "mouth_determined": "head", "mouth_speaking": "head",
    "prop_cup": "right_hand", "prop_windmill": "right_hand", "prop_windmill_wheel": "prop_windmill", "prop_water": "prop_cup",
}
REQUIRED = set(PARENTS) - {
    "prop_cup", "prop_windmill", "prop_windmill_wheel", "prop_water",
    "mouth_laughing", "mouth_sad", "mouth_worried", "mouth_crying", "mouth_angry", "mouth_scared",
    "mouth_excited", "mouth_confused", "mouth_determined", "mouth_speaking",
}
DRAW_ORDER = (
    "left_upper_leg", "left_lower_leg", "left_foot", "right_upper_leg", "right_lower_leg", "right_foot",
    "left_upper_arm", "left_forearm", "left_hand", "torso", "right_upper_arm", "right_forearm",
    "right_hand", "head", "left_eye", "right_eye", "mouth_neutral",
)
MAX_ARCHIVE = 30 * 1024 * 1024
MAX_UNPACKED = 64 * 1024 * 1024


class Layer(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    file: str = Field(min_length=1, max_length=180)
    pivot: tuple[float, float]


class RigManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    version: Literal[1]
    canvas_width: int = Field(ge=64, le=2048)
    canvas_height: int = Field(ge=64, le=2048)
    facing: Literal["front", "left", "right"]
    layers: dict[str, Layer]

    @model_validator(mode="after")
    def check_layers(self):
        unknown = set(self.layers) - set(PARENTS)
        missing = REQUIRED - set(self.layers)
        if unknown or missing:
            raise ValueError(f"Rig layers missing: {', '.join(sorted(missing)) or 'none'}; unsupported: {', '.join(sorted(unknown)) or 'none'}.")
        files = []
        for name, layer in self.layers.items():
            x, y = layer.pivot
            if not (0 <= x <= self.canvas_width and 0 <= y <= self.canvas_height):
                raise ValueError(f"Pivot for {name} is outside the canvas.")
            path = PurePosixPath(layer.file)
            if path.is_absolute() or ".." in path.parts or "\\" in layer.file or path.suffix.lower() != ".png":
                raise ValueError("Rig layer paths must be relative PNG paths.")
            files.append(layer.file)
        if len(files) != len(set(files)):
            raise ValueError("Each rig layer must have its own PNG file.")
        if "prop_water" in self.layers and "prop_cup" not in self.layers:
            raise ValueError("A water layer requires a cup layer.")
        if "prop_windmill_wheel" in self.layers and "prop_windmill" not in self.layers:
            raise ValueError("A windmill wheel requires a windmill handle layer.")
        return self


def inspect_rig(path: Path, make_preview: bool = False) -> tuple[dict, bytes | None]:
    """Validate files, sizes, layer dimensions, and optionally build a neutral review image."""
    path = Path(path)
    if not path.is_file() or not 0 < path.stat().st_size <= MAX_ARCHIVE:
        raise ValueError("Rig ZIP must be non-empty and no larger than 30 MiB.")
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 40:
                raise ValueError("The rig ZIP contains too many files.")
            names = [info.filename for info in entries if not info.is_dir()]
            if len(names) != len(set(names)) or "manifest.json" not in names:
                raise ValueError("The rig ZIP needs one manifest.json and no duplicate files.")
            if sum(info.file_size for info in entries) > MAX_UNPACKED:
                raise ValueError("Unpacked rig files must fit within 64 MiB.")
            for info in entries:
                name = PurePosixPath(info.filename)
                mode = info.external_attr >> 16
                if name.is_absolute() or ".." in name.parts or "\\" in info.filename or stat.S_ISLNK(mode):
                    raise ValueError("The rig ZIP contains an unsafe path or symbolic link.")
                if info.flag_bits & 1:
                    raise ValueError("Encrypted ZIP entries are not supported.")
            if archive.getinfo("manifest.json").file_size > 128 * 1024:
                raise ValueError("Rig manifest is too large.")
            manifest = RigManifest.model_validate(json.loads(archive.read("manifest.json")))
            wanted = {"manifest.json", *(layer.file for layer in manifest.layers.values())}
            if set(names) != wanted:
                raise ValueError("The ZIP must contain only manifest.json and the referenced PNG layers.")
            preview = Image.new("RGBA", (manifest.canvas_width, manifest.canvas_height)) if make_preview else None
            layers = {}
            for name, layer in manifest.layers.items():
                blob = archive.read(layer.file)
                with Image.open(io.BytesIO(blob)) as image:
                    if image.format != "PNG" or image.mode != "RGBA" or image.size != (manifest.canvas_width, manifest.canvas_height):
                        raise ValueError(f"{name} must be a transparent RGBA PNG matching the canvas size.")
                    image.load()
                    if image.getchannel("A").getextrema() in {(255, 255), (0, 0)}:
                        raise ValueError(f"{name} has no transparency; use separate transparent layers.")
                    if preview is not None and name in DRAW_ORDER:
                        layers[name] = image.copy()
            if preview is not None:
                for name in DRAW_ORDER:
                    preview.alpha_composite(layers[name])
                result = io.BytesIO()
                preview.save(result, format="PNG")
                return manifest.model_dump(mode="json"), result.getvalue()
            return manifest.model_dump(mode="json"), None
    except (zipfile.BadZipFile, KeyError, UnidentifiedImageError, OSError, json.JSONDecodeError, ValidationError) as exc:
        raise ValueError(f"The layered rig ZIP is invalid: {exc}") from exc


def extract_rig(path: Path, destination: Path, manifest: dict) -> dict[str, str]:
    """Copy only previously validated PNG entries into a private job folder."""
    destination.mkdir(parents=True, exist_ok=True)
    extracted = {}
    with zipfile.ZipFile(path) as archive:
        for name, layer in manifest["layers"].items():
            target = destination / (name + ".png")
            target.write_bytes(archive.read(layer["file"]))
            extracted[name] = str(target.resolve())
    return extracted
