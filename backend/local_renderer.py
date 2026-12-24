"""Single-worker, persistent local Godot shot rendering.

Only previously approved artwork and validated data are passed to Godot.
The first renderer is a cutout prototype, not a generative video model.
"""
from __future__ import annotations

import fcntl
import array
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .animation_schema import AnimationPlan
from .database import ROOT, now, shot_revision, stable_json
from .h3 import fingerprint
from .local_compute import LOCAL_COMPUTE_LOCK
from .media import inspect_asset, validate_generated_video
from .rig_assets import extract_rig, inspect_rig

DISK_RESERVE = 2 * 1024**3
ACTIVE_STATES = {"queued", "paused_queued", "processing", "validating", "pausing", "paused", "cancel_requested"}


def find_godot(root: Path = ROOT) -> str | None:
    candidates = [
        root / ".tools/godot-4.8/Godot.app/Contents/MacOS/Godot",
        Path("/Applications/Godot.app/Contents/MacOS/Godot"),
    ]
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return str(path.resolve())
    return shutil.which("godot") or shutil.which("godot4")


def video_size(ratio: str, quality: str) -> tuple[int, int]:
    if ratio not in {"16:9", "9:16"} or quality not in {"preview", "final"}:
        raise ValueError("Choose a supported aspect ratio and preview or final quality.")
    landscape = (640, 360) if quality == "preview" else (1920, 1080)
    return landscape if ratio == "16:9" else tuple(reversed(landscape))


def estimated_working_bytes(width: int, height: int, fps: int, seconds: int) -> int:
    # Conservative estimate for the AVI intermediate plus a small MP4 and bookkeeping.
    return int(width * height * 3 * fps * seconds * 1.1) + 128 * 1024**2


def approximate_mouth_frames(path: Path, fps: int) -> list[bool]:
    """Estimate open-mouth frames from a supplied dialogue waveform, not phonemes."""
    try:
        result = subprocess.run([shutil.which("ffmpeg"), "-nostdin", "-v", "error", "-i", str(path),
                                 "-t", "15.1", "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
                                capture_output=True, check=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Could not inspect the dialogue recording for approximate mouth movement.") from exc
    samples = array.array("h")
    samples.frombytes(result.stdout[:len(result.stdout) // 2 * 2])
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        raise ValueError("The dialogue recording contains no decodable samples.")
    windows = []
    frame_count = int((len(samples) * fps + 7999) // 8000)
    for frame in range(frame_count):
        start, end = round(frame * 8000 / fps), round((frame + 1) * 8000 / fps)
        part = samples[start:end]
        windows.append((sum(value * value for value in part) / max(len(part), 1)) ** 0.5)
    if max(windows) < 150:
        raise ValueError("The dialogue recording is silent; use an audible recording for mouth movement.")
    threshold = max(150.0, max(windows) * 0.12)
    return [level >= threshold for level in windows]


def _windmill_reviewed(db, character_hash: str) -> bool:
    try:
        shot = db.project("storybook_test")["shots"][0]
        for job in db.jobs("storybook_test"):
            request = job["request"]
            if (job["shot_id"] == shot["id"] and job["state"] == "completed"
                    and request.get("provider") == "local_godot"
                    and request.get("source_revision") == shot["revision"]
                    and request.get("character_sha256") == character_hash
                    and request.get("duration") == 10 and job.get("reviewed_sha256")):
                path = Path(job.get("output_path") or "")
                if path.is_file() and fingerprint(path) == job["reviewed_sha256"]:
                    return True
    except (KeyError, OSError):
        return False
    return False


class LocalAnimationManager:
    def __init__(self, db, root: Path = ROOT, godot_path: str | None = None):
        self.db = db
        self.root = Path(root).resolve()
        self.godot_path = godot_path
        self._worker = None
        self._lock_file = None
        self._guard = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._process = None
        self._paused_phases = {}
        self.diagnostic_path = None

    def preflight(self, project_id: str, shot_id: str, rig_id: str, environment_id: str, quality: str,
                  *, environment_layer_ids: dict[str, str] | None = None, check_space: bool = True) -> dict:
        project = self.db.project(project_id)
        shot = next((item for item in project["shots"] if item["id"] == shot_id), None)
        if not shot:
            raise KeyError("Shot not found.")
        if shot.get("character_ids", ["monu_v1"]) != ["monu_v1"]:
            raise ValueError("The local renderer currently supports Monu alone.")
        refs = self.db.approved_series_references("monu_v1", environment_id)
        character = self.db.character("monu_v1")
        rig = self.db.require_approved_rig(rig_id)
        if not Path(rig["path"]).resolve().is_relative_to((self.root / "uploads" / "rigs").resolve()):
            raise ValueError("The character rig is outside the local uploads folder.")
        manifest, _ = inspect_rig(Path(rig["path"]))
        if manifest != rig["manifest"]:
            raise ValueError("The rig manifest changed; upload and review it again.")
        saved = self.db.animation_plan(project_id, shot_id)
        if not saved["plan"] or saved["stale"]:
            raise ValueError("Save an up-to-date motion plan before rendering.")
        plan = AnimationPlan.model_validate(saved["plan"])
        if plan.narration != shot.get("narration", "") or plan.dialogue != shot.get("dialogue", ""):
            raise ValueError("The motion plan's narration and dialogue must match the storyboard.")
        if plan.environment_id not in {"environment_pending", environment_id}:
            raise ValueError("The motion plan references a different environment.")
        track = plan.characters[0]
        fps = int(project.get("fps", 24))
        if fps not in {24, 30}:
            raise ValueError("Local rendering supports 24 or 30 fps.")
        if len(plan.characters) != 1 or track.character_id != "monu_v1" or track.facing != manifest["facing"]:
            raise ValueError("Choose a rig that matches Monu's planned facing direction.")
        if any(emotion.time > float(plan.duration_seconds) - 1 / fps + 1e-8 for emotion in track.emotions):
            raise ValueError("The final expression starts after the last frame. Move it earlier in the shot.")
        if re.search(r"\b(?:sparrow|bird|birds|chidiya)\b|चिड़िया", shot.get("action", ""), re.IGNORECASE) and not plan.actors:
            raise ValueError("This shot includes a bird. Add an approved sparrow to the motion plan first.")
        environment_layer_ids = environment_layer_ids or {}
        if set(environment_layer_ids) != set(plan.environmental_motion):
            raise ValueError("Select an approved transparent PNG layer for each planned leaves, grass or clouds movement.")
        layers = manifest["layers"]
        dialogue_audio = None
        if str(shot.get("dialogue") or "").strip():
            selected = next((item for item in self.db.shot_audio(project_id)
                             if item["shot_id"] == shot_id and item["role"] == "dialogue"), None)
            if not selected or selected["stale"]:
                raise ValueError("Attach a current dialogue recording in Timeline before rendering a speaking shot.")
            if "mouth_speaking" not in layers:
                raise ValueError("This speaking shot needs a mouth_speaking layer in the approved rig.")
            asset = self.db.asset(selected["asset_id"])
            self.db._require_unchanged(asset, selected["asset_sha256"])
            path = Path(asset["path"]).resolve()
            if asset["kind"] != "audio" or asset["purpose"] != "dialogue" or not path.is_relative_to((self.root / "uploads").resolve()):
                raise ValueError("The dialogue recording must be an uploaded audio file.")
            info = inspect_asset(path, "dialogue")
            if selected["start_offset"] + info["duration_seconds"] > shot["duration"] + 0.001:
                raise ValueError("The dialogue recording no longer fits within this shot.")
            for cue in plan.mouth_cues:
                if cue.start < selected["start_offset"] or cue.end > selected["start_offset"] + info["duration_seconds"] + 0.001:
                    raise ValueError("Manual mouth cues must fit within the assigned dialogue recording.")
            dialogue_audio = {"id": asset["id"], "sha256": asset["sha256"],
                              "offset": selected["start_offset"], "duration": info["duration_seconds"]}
        elif plan.mouth_cues:
            raise ValueError("Manual mouth cues require dialogue text and an assigned recording.")
        actor_assets = {}
        for actor in plan.actors:
            expected_size = None
            for asset_id in (actor.body_asset_id, actor.left_wing_asset_id, actor.right_wing_asset_id):
                asset = self.db.asset(asset_id)
                path = Path(asset["path"]).resolve()
                if (asset["kind"] != "image" or asset["purpose"] != "sprite" or not asset["approved"]
                        or not path.is_relative_to((self.root / "uploads").resolve())):
                    raise ValueError("Approve each uploaded sparrow artwork layer before rendering.")
                self.db._require_unchanged(asset)
                metadata = inspect_asset(path, "sprite")
                size = (metadata["width"], metadata["height"])
                if expected_size is not None and size != expected_size:
                    raise ValueError("All sparrow artwork layers must have the same canvas dimensions.")
                expected_size = size
                actor_assets[asset_id] = asset["sha256"]
        for emotion in track.emotions:
            if "mouth_" + emotion.expression not in layers:
                raise ValueError(f"The rig has no mouth layer for {emotion.expression}.")
        for interaction in plan.object_interactions:
            if "prop_" + interaction.prop not in layers:
                raise ValueError(f"The rig needs a {interaction.prop} layer for this interaction.")
            if interaction.prop == "windmill" and "prop_windmill_wheel" not in layers:
                raise ValueError("The windmill needs a separate wheel layer so it can rotate.")
            if interaction.action == "pour" and "prop_water" not in layers:
                raise ValueError("A pour needs a separate water layer.")
        interactions = sorted(plan.object_interactions, key=lambda item: (item.start, item.end))
        if any(second.start < first.end for first, second in zip(interactions, interactions[1:])):
            raise ValueError("The current rig has one prop hand; prop interactions cannot overlap.")
        for action in track.actions:
            if action.animation == "pour_water" and not any(
                    item.prop == "cup" and item.action == "pour" and item.start == action.start and item.end == action.end
                    for item in plan.object_interactions):
                raise ValueError("A pouring action needs a cup and matching timed pour interaction.")
        if project_id == "storybook_test":
            if shot["duration"] != 10 or not any(item.prop == "windmill" for item in plan.object_interactions):
                raise ValueError("The first test must be the 10-second windmill shot with its windmill interaction.")
        elif not _windmill_reviewed(self.db, character["approved_sha256"]):
            raise ValueError("Render and review the 10-second windmill test before an episode shot.")
        environment = refs[-1]
        env_path = Path(environment["path"]).resolve()
        if not env_path.is_relative_to((self.root / "uploads").resolve()) or env_path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError("Use an uploaded PNG, JPEG or WebP environment image.")
        environment_layers = {}
        try:
            with Image.open(env_path) as background:
                background_size = background.size
            for name, asset_id in environment_layer_ids.items():
                asset = self.db.asset(asset_id)
                path = Path(asset["path"]).resolve()
                if (asset["kind"] != "image" or asset["purpose"] != "environment" or not asset["approved"]
                        or path.suffix.lower() != ".png" or not path.is_relative_to((self.root / "uploads").resolve())):
                    raise ValueError(f"The {name} layer must be an approved uploaded PNG environment image.")
                self.db._require_unchanged(asset)
                with Image.open(path) as image:
                    if image.mode != "RGBA" or image.size != background_size:
                        raise ValueError(f"The {name} layer must be transparent RGBA and match the background dimensions.")
                    if image.getchannel("A").getextrema() in {(255, 255), (0, 0)}:
                        raise ValueError(f"The {name} layer must contain both artwork and transparency.")
                environment_layers[name] = {"id": asset_id, "sha256": asset["sha256"]}
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("An environment image or animation layer could not be read.") from exc
        width, height = video_size(project.get("ratio", "16:9"), quality)
        estimate = estimated_working_bytes(width, height, fps, int(shot["duration"]))
        if check_space and shutil.disk_usage(self.root).free < estimate + DISK_RESERVE:
            raise ValueError(f"Not enough disk space: allow about {estimate / 1024**3:.1f} GiB for this render plus 2 GiB free.")
        godot = self.godot_path or find_godot(self.root)
        if not godot or not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise ValueError("Godot, FFmpeg and FFprobe are required for local rendering.")
        return {
            "provider": "local_godot", "source_revision": shot["revision"], "duration": shot["duration"],
            "character_sha256": character["approved_sha256"], "environment_id": environment_id,
            "environment_sha256": environment["sha256"], "rig_id": rig_id, "rig_sha256": rig["sha256"],
            "environment_layers": environment_layers,
            "actor_assets": actor_assets,
            "dialogue_audio": dialogue_audio,
            "plan": plan.model_dump(mode="json"), "ratio": project.get("ratio", "16:9"),
            "fps": fps, "width": width, "height": height, "quality": quality,
            "estimated_working_bytes": estimate,
        }

    def start(self):
        with self._guard:
            if self._worker and self._worker.is_alive():
                return
            (self.root / "data").mkdir(parents=True, exist_ok=True)
            lock_file = (self.root / "data/local-render.lock").open("a+")
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                lock_file.close()
                raise ValueError("Another studio process owns the local render queue.") from exc
            self._lock_file = lock_file
            self._stop.clear()
            with self.db.connect() as connection:
                connection.execute(
                    """UPDATE jobs SET state='failed',error=?,updated_at=?
                       WHERE json_extract(request_json,'$.provider')='local_godot'
                       AND state IN ('processing','validating','pausing','paused','cancel_requested')""",
                    ("Rendering was interrupted. Retry after checking the artwork and space.", now()))
            self._worker = threading.Thread(target=self._loop, name="local-godot-render", daemon=True)
            self._worker.start()

    def close(self):
        self._stop.set()
        self._wake.set()
        process = self._process
        if process and process.poll() is None:
            self._terminate(process)
        if self._worker:
            self._worker.join(timeout=5)
        if self._lock_file and (not self._worker or not self._worker.is_alive()):
            fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_UN)
            self._lock_file.close()
            self._lock_file = None

    def submit(self, project_id: str, shot_id: str, rig_id: str, environment_id: str, quality: str,
               allow_large_working_space: bool = False, environment_layer_ids: dict[str, str] | None = None) -> dict:
        request = self.preflight(project_id, shot_id, rig_id, environment_id, quality,
                                 environment_layer_ids=environment_layer_ids)
        if request["estimated_working_bytes"] >= 512 * 1024**2 and not allow_large_working_space:
            raise ValueError("Approve the displayed temporary storage estimate before starting this render.")
        self.start()
        job_id = uuid.uuid4().hex
        request_hash = hashlib.sha256(("local_godot:" + job_id).encode()).hexdigest()
        with self.db.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT data_json FROM shots WHERE id=? AND project_id=?", (shot_id, project_id)).fetchone()
            saved = connection.execute("SELECT data_json,source_revision FROM animation_plans WHERE shot_id=? AND project_id=?",
                                       (shot_id, project_id)).fetchone()
            if not row or not saved or shot_revision(json.loads(row["data_json"])) != request["source_revision"]:
                raise ValueError("The shot changed; review it again before rendering.")
            if saved["source_revision"] != request["source_revision"] or json.loads(saved["data_json"]) != request["plan"]:
                raise ValueError("The motion plan changed; review it again before rendering.")
            pending = connection.execute(
                "SELECT 1 FROM jobs WHERE shot_id=? AND state IN ('queued','paused_queued','processing','validating','pausing','paused','cancel_requested','submitted','downloading')",
                (shot_id,)).fetchone()
            if pending:
                raise ValueError("This shot already has a pending render.")
            connection.execute("INSERT INTO jobs VALUES (?,?,?,?,?,'queued',NULL,0,NULL,NULL,NULL,?,?)",
                               (job_id, project_id, shot_id, request_hash, stable_json(request), now(), now()))
        self._wake.set()
        return self.db.job(job_id)

    def cancel(self, job_id: str):
        with self.db.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT state,request_json FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row or json.loads(row["request_json"]).get("provider") != "local_godot":
                raise KeyError("Local render job not found.")
            if row["state"] not in {"queued", "paused_queued", "processing", "validating", "pausing", "paused"}:
                raise ValueError("Only a queued or active local render can be cancelled.")
            state = "cancelled" if row["state"] in {"queued", "paused_queued"} else "cancel_requested"
            connection.execute("UPDATE jobs SET state=?,error=NULL,updated_at=? WHERE id=?", (state, now(), job_id))
        self._wake.set()
        return self.db.job(job_id)

    def pause(self, job_id: str):
        with self.db.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT state,request_json FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row or json.loads(row["request_json"]).get("provider") != "local_godot":
                raise KeyError("Local render job not found.")
            if row["state"] not in {"queued", "processing", "validating"}:
                raise ValueError("Only a queued or running local render can be paused.")
            self._paused_phases[job_id] = row["state"]
            state = "paused_queued" if row["state"] == "queued" else "pausing"
            connection.execute("UPDATE jobs SET state=?,updated_at=? WHERE id=?", (state, now(), job_id))
        self._wake.set()
        return self.db.job(job_id)

    def resume(self, job_id: str):
        with self.db.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT state,request_json FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row or json.loads(row["request_json"]).get("provider") != "local_godot":
                raise KeyError("Local render job not found.")
            if row["state"] == "paused_queued":
                state = "queued"
            elif row["state"] in {"pausing", "paused"} and self._paused_phases.get(job_id) in {"processing", "validating"}:
                state = self._paused_phases[job_id]
            else:
                raise ValueError("This local render is not paused. Retry an interrupted job instead.")
            connection.execute("UPDATE jobs SET state=?,updated_at=? WHERE id=?", (state, now(), job_id))
        self._wake.set()
        return self.db.job(job_id)

    def retry(self, job_id: str):
        job = self.db.job(job_id)
        request = job["request"]
        if request.get("provider") != "local_godot" or job["state"] not in {"failed", "cancelled"}:
            raise ValueError("Only a failed or cancelled local render can be retried.")
        checked = self.preflight(job["project_id"], job["shot_id"], request["rig_id"],
                                 request["environment_id"], request["quality"],
                                 environment_layer_ids={name: value["id"] for name, value in request.get("environment_layers", {}).items()})
        if checked != request:
            raise ValueError("The shot, plan, artwork or settings changed; submit a new render.")
        self.start()
        with self.db.connect() as connection:
            changed = connection.execute(
                "UPDATE jobs SET state='queued',error=NULL,usage_json=NULL,updated_at=? WHERE id=? AND state IN ('failed','cancelled')",
                (now(), job_id)).rowcount
            if not changed:
                raise ValueError("The job changed; refresh the queue.")
        self._wake.set()
        return self.db.job(job_id)

    def _loop(self):
        while not self._stop.is_set():
            if not LOCAL_COMPUTE_LOCK.acquire(timeout=0.3):
                continue
            job_id = None
            try:
                with self.db.connect() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    row = connection.execute(
                        """SELECT id FROM jobs WHERE state='queued'
                           AND json_extract(request_json,'$.provider')='local_godot' ORDER BY created_at,id LIMIT 1""").fetchone()
                    if row:
                        job_id = row["id"]
                        connection.execute("UPDATE jobs SET state='processing',updated_at=? WHERE id=? AND state='queued'",
                                           (now(), job_id))
                if job_id:
                    try:
                        self._render(job_id)
                    except Exception as exc:
                        job = self.db.job(job_id)
                        state = "cancelled" if job["state"] == "cancel_requested" else "failed"
                        self.db.update_job(job_id, state=state, error=str(exc)[:500])
            finally:
                if job_id:
                    self._paused_phases.pop(job_id, None)
                LOCAL_COMPUTE_LOCK.release()
            if not job_id:
                self._wake.wait(1)
                self._wake.clear()

    def _check_snapshot(self, job, *, check_space=True):
        request = job["request"]
        checked = self.preflight(job["project_id"], job["shot_id"], request["rig_id"],
                                 request["environment_id"], request["quality"], check_space=check_space,
                                 environment_layer_ids={name: value["id"] for name, value in request.get("environment_layers", {}).items()})
        if checked != request:
            raise ValueError("The storyboard, motion plan, artwork or settings changed; make a new render.")

    @staticmethod
    def _terminate(process):
        try:
            if process.stdin:
                process.stdin.write(b"cancel\n")
                process.stdin.flush()
            process.wait(timeout=5)
            return
        except (BrokenPipeError, ProcessLookupError, subprocess.TimeoutExpired):
            pass
        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=4)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def _wait_if_paused(self, job_id):
        while True:
            state = self.db.job(job_id)["state"]
            if self._stop.is_set() or state == "cancel_requested":
                raise ValueError("Rendering was cancelled or interrupted.")
            if state == "pausing":
                with self.db.connect() as connection:
                    connection.execute("UPDATE jobs SET state='paused',updated_at=? WHERE id=? AND state='pausing'", (now(), job_id))
            elif state != "paused":
                return
            time.sleep(0.2)

    def _run(self, args, job_id, progress_path: Path | None = None, total_frames: int = 0):
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as log:
            watchdog = ROOT / "backend/render_watchdog.py"
            process = subprocess.Popen([sys.executable, str(watchdog), *args], stdin=subprocess.PIPE,
                                       stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            self._process = process
            previous = -1
            suspended = False
            active_time = 0.0
            try:
                while process.poll() is None:
                    current = self.db.job(job_id)
                    if self._stop.is_set() or current["state"] == "cancel_requested":
                        self._terminate(process)
                        raise ValueError("Rendering was cancelled or interrupted.")
                    if shutil.disk_usage(self.root).free < DISK_RESERVE:
                        self._terminate(process)
                        raise ValueError("Rendering stopped to preserve 2 GiB of free disk space.")
                    if current["state"] == "pausing" and not suspended:
                        try:
                            process.stdin.write(b"pause\n")
                            process.stdin.flush()
                            suspended = True
                        except BrokenPipeError:
                            pass
                        with self.db.connect() as connection:
                            connection.execute("UPDATE jobs SET state='paused',updated_at=? WHERE id=? AND state='pausing'",
                                               (now(), job_id))
                    elif suspended and current["state"] not in {"paused", "pausing"}:
                        try:
                            process.stdin.write(b"resume\n")
                            process.stdin.flush()
                        except BrokenPipeError:
                            pass
                        suspended = False
                    if not suspended:
                        active_time += 0.3
                        if active_time > 1800:
                            self._terminate(process)
                            raise ValueError("The local render timed out; retry or use preview quality.")
                    if progress_path and progress_path.is_file():
                        try:
                            frame = int(progress_path.read_text().strip())
                            if frame != previous:
                                previous = frame
                                with self.db.connect() as connection:
                                    connection.execute("UPDATE jobs SET usage_json=?,updated_at=? WHERE id=?",
                                                       (stable_json({"frame": frame, "total_frames": total_frames}), now(), job_id))
                        except (ValueError, OSError):
                            pass
                    time.sleep(0.3)
                if process.returncode:
                    log.seek(0)
                    raise ValueError("Local render failed: " + log.read()[-700:])
                self._wait_if_paused(job_id)
            finally:
                if process.stdin:
                    process.stdin.close()
                self._process = None

    def _render(self, job_id: str):
        job = self.db.job(job_id)
        self._check_snapshot(job)
        request = job["request"]
        rig = self.db.require_approved_rig(request["rig_id"])
        manifest, _ = inspect_rig(Path(rig["path"]))
        environment = self.db.asset(request["environment_id"])
        scratch = self.root / "temp"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="local-godot-", dir=scratch) as folder:
            work = Path(folder)
            layer_paths = extract_rig(Path(rig["path"]), work / "layers", manifest)
            progress = work / "progress.txt"
            config = {"rig": manifest, "plan": request["plan"], "layer_paths": layer_paths,
                      "environment_path": environment["path"], "fps": request["fps"],
                      "environment_layers": {name: self.db.asset(value["id"])["path"]
                                             for name, value in request.get("environment_layers", {}).items()},
                      "actor_paths": {asset_id: self.db.asset(asset_id)["path"]
                                      for asset_id in request.get("actor_assets", {})},
                      "width": request["width"], "height": request["height"], "progress_path": str(progress)}
            if request.get("dialogue_audio"):
                speech = request["dialogue_audio"]
                asset = self.db.asset(speech["id"])
                config["lip_sync"] = {"offset": speech["offset"],
                                      "open_frames": approximate_mouth_frames(Path(asset["path"]), request["fps"])}
            if self.diagnostic_path is not None:
                config["diagnostic_path"] = str(self.diagnostic_path)
            config_path = work / "shot.json"
            config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            # MovieWriter fixes its viewport before a scene's _ready(), so use
            # a tiny per-job project with the requested dimensions from startup.
            godot_project = work / "godot"
            godot_project.mkdir()
            for filename in ("shot.gd", "shot.tscn"):
                shutil.copyfile(ROOT / "local_renderer/godot" / filename, godot_project / filename)
            (godot_project / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="Monu Local Shot"\n'
                f'[display]\nwindow/size/viewport_width={request["width"]}\n'
                f'window/size/viewport_height={request["height"]}\n'
                f'window/size/window_width_override={request["width"]}\n'
                f'window/size/window_height_override={request["height"]}\n'
                '[rendering]\nrenderer/rendering_method="gl_compatibility"\n', encoding="utf-8")
            avi = work / "shot.avi"
            output = work / "shot.mp4"
            frames = request["duration"] * request["fps"]
            godot = self.godot_path or find_godot(self.root)
            args = [godot, "--path", str(godot_project), "res://shot.tscn",
                    "--rendering-method", "gl_compatibility", "--audio-driver", "Dummy",
                    "--resolution", f'{request["width"]}x{request["height"]}',
                    "--write-movie", str(avi), "--fixed-fps", str(request["fps"]),
                    "--quit-after", str(frames), "--", str(config_path)]
            self._run(args, job_id, progress, frames)
            with self.db.connect() as connection:
                changed = connection.execute(
                    "UPDATE jobs SET state='validating',usage_json=?,updated_at=? WHERE id=? AND state='processing'",
                    (stable_json({"frame": frames, "total_frames": frames, "stage": "encoding"}), now(), job_id)).rowcount
                if not changed:
                    raise ValueError("Rendering was cancelled or interrupted.")
            self._run([shutil.which("ffmpeg"), "-nostdin", "-v", "error", "-y", "-i", str(avi), "-an",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                       "-movflags", "+faststart", str(output)], job_id)
            info = validate_generated_video(output, int(request["duration"]), full_decode=True)
            if (info["width"], info["height"]) != (request["width"], request["height"]):
                raise ValueError(f'Godot rendered {info["width"]}x{info["height"]}, not {request["width"]}x{request["height"]}.')
            if info["fps"] not in {str(request["fps"]), f'{request["fps"]}/1'} or info["codec"] != "h264":
                raise ValueError("The rendered codec or frame rate is incorrect.")
            self._check_snapshot(self.db.job(job_id), check_space=False)
            self._wait_if_paused(job_id)
            destination = self.root / "outputs" / job["project_id"] / "clips" / (job_id + ".mp4")
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.resolve().is_relative_to((self.root / "outputs").resolve()) or destination.exists():
                raise ValueError("The render destination is unsafe or already exists.")
            with self.db.connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute("SELECT state FROM jobs WHERE id=?", (job_id,)).fetchone()
                shot_row = connection.execute("SELECT data_json FROM shots WHERE id=? AND project_id=?",
                                              (job["shot_id"], job["project_id"])).fetchone()
                if not row or row["state"] != "validating" or not shot_row:
                    raise ValueError("Rendering was cancelled or interrupted.")
                if shot_revision(json.loads(shot_row["data_json"])) != request["source_revision"]:
                    raise ValueError("The shot changed while rendering.")
                os.replace(output, destination)
                connection.execute("UPDATE jobs SET state='completed',output_path=?,usage_json=?,error=NULL,updated_at=? WHERE id=?",
                                   (str(destination), stable_json(info), now(), job_id))
                connection.execute("UPDATE shots SET selected_job_id=? WHERE id=? AND project_id=?",
                                   (job_id, job["shot_id"], job["project_id"]))
