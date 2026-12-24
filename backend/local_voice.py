"""Opt-in Kokoro voice runner. It never downloads models or calls a cloud API."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

from .h3 import fingerprint
from .media import inspect_asset
from .local_compute import LOCAL_COMPUTE_LOCK

VOICE_HASHES = {
    "hf_alpha": "06906fe05746d13a79c5c01e21fd7233b05027221a933c9ada650f5aafc8f044",
    "hm_omega": "b55f02a8e8483fffe0afa566e7d22ed8013acf47ad4f6bbee2795a840155703e",
}
MODEL_HASH = "496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4"


def capabilities(root: Path) -> dict:
    root = Path(root)
    python = root / ".tools/voice-venv/bin/python"
    model_dir = root / ".tools/kokoro"
    base_ready = python.is_file() and (model_dir / "config.json").is_file() and (model_dir / "kokoro-v1_0.pth").is_file()
    try:
        ready = json.loads((model_dir / "voice-ready.json").read_text(encoding="utf-8"))
        tested = ready.get("voices", []) if ready.get("model_sha256") == MODEL_HASH else []
    except (OSError, ValueError, AttributeError):
        tested = []
    available = [name for name in VOICE_HASHES if name in tested and (model_dir / "voices" / f"{name}.pt").is_file()] if base_ready else []
    return {"installed": bool(available), "voices": available, "provider": "kokoro_local",
            "note": "Hindi voice quality needs listening review; voice synthesis runs on this Mac."}


def synthesize(db, root: Path, project_id: str, shot_id: str, role: str, voice: str, speed: float) -> dict:
    if role not in {"narration", "dialogue"} or voice not in VOICE_HASHES or not 0.7 <= speed <= 1.3:
        raise ValueError("Choose a supported voice, speech type and speed.")
    if voice not in capabilities(root)["voices"]:
        raise ValueError("The local Hindi voice model and dependencies are not installed.")
    project = db.project(project_id)
    shot = next((item for item in project["shots"] if item["id"] == shot_id), None)
    if not shot:
        raise KeyError("Shot not found.")
    text = str(shot.get(role) or "").strip()
    if not text:
        raise ValueError(f"Add {role} text to the storyboard shot first.")
    if len(text) > 2000:
        raise ValueError("Local voice text must be 2,000 characters or less.")
    model_dir = Path(root) / ".tools/kokoro"
    if fingerprint(model_dir / "kokoro-v1_0.pth") != MODEL_HASH or fingerprint(model_dir / "voices" / f"{voice}.pt") != VOICE_HASHES[voice]:
        raise ValueError("The local model or voice file changed. Reinstall from the reviewed source.")
    if shutil.disk_usage(root).free < 2 * 1024**3:
        raise ValueError("At least 2 GiB must remain free before generating a recording.")
    if not LOCAL_COMPUTE_LOCK.acquire(blocking=False):
        raise ValueError("Another local voice or render is active; wait for it to finish.")
    path = None
    asset_saved = False
    try:
        folder = Path(root) / "uploads"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (uuid.uuid4().hex + ".wav")
        with db.connect() as connection:
            active = connection.execute(
                """SELECT 1 FROM jobs WHERE json_extract(request_json,'$.provider')='local_godot'
                   AND state IN ('processing','validating','pausing','paused','cancel_requested') LIMIT 1""").fetchone()
        if active:
            raise ValueError("Wait for the local render to finish or cancel it before generating a voice.")
        env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR") if key in os.environ}
        env.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
                    "HF_HUB_DISABLE_TELEMETRY": "1", "TOKENIZERS_PARALLELISM": "false", "PYTHONNOUSERSITE": "1"})
        payload = {"model_dir": str(model_dir), "voice": voice, "text": text, "speed": speed, "output": str(path)}
        worker = Path(__file__).resolve().parent / "kokoro_worker.py"
        try:
            result = subprocess.run([str(Path(root) / ".tools/voice-venv/bin/python"), str(worker)],
                                    input=json.dumps(payload, ensure_ascii=False), capture_output=True, text=True,
                                    env=env, timeout=300, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError("The local Hindi voice could not start or timed out.") from exc
        if result.returncode:
            raise ValueError("Local Hindi voice generation failed: " + result.stderr.strip()[-400:])
        metadata = inspect_asset(path, "dialogue")
        asset = db.add_asset(f"{shot['title']} - {role} ({voice}).wav", "audio", "dialogue", path,
                             {**metadata, "provider": "kokoro_local", "voice": voice, "speed": speed})
        asset_saved = True
        try:
            tracks = db.set_shot_audio(project_id, shot_id, asset["id"], role, 0, metadata["duration_seconds"],
                                       expected_revision=shot["revision"])
            return {"asset": asset, "tracks": tracks, "attached": True}
        except ValueError as exc:
            # The user can keep this recording and extend the shot or select it later.
            return {"asset": asset, "tracks": db.shot_audio(project_id), "attached": False,
                    "warning": str(exc)}
    except Exception:
        if not asset_saved and path is not None:
            path.unlink(missing_ok=True)
        raise
    finally:
        LOCAL_COMPUTE_LOCK.release()
