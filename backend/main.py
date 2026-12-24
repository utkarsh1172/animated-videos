"""Local HTTP API for the Monu animation studio."""

from __future__ import annotations

import json
import math
import os
import shutil
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from decimal import Decimal, ROUND_DOWN
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .catalog import DEMO_PROJECT
from .animation_library import SUPPORTED_ACTIONS, SUPPORTED_EXPRESSIONS
from .animation_planner import generate_animation_plan
from .animation_schema import AnimationPlan
from .character_manifest import sync_monu_manifest
from .database import ROOT, StudioDatabase
from .gemini import generate_screenplay
from .h3 import CONTENT_TYPES, MEDIA_LIMITS, H3Error, fingerprint
from .jobs import dry_run, resume_job, start_job
from .local_video import compile_local_visual_prompt
from .local_renderer import LocalAnimationManager, find_godot
from .local_voice import capabilities as voice_capabilities, synthesize as synthesize_local_voice
from .media import export_timeline, inspect_asset, subtitles_srt, validate_generated_video
from .ollama import generate_local_screenplay
from .prompt_compiler import compile_prompt
from .rig_assets import MAX_ARCHIVE, inspect_rig
from .storybook_style import STYLE_ID

load_dotenv(ROOT / ".env", override=False)


class ReferenceSelection(BaseModel):
    asset_id: str


class CharacterEdit(BaseModel):
    description: str = Field(min_length=1, max_length=3000)
    personality: str = Field(default="", max_length=1000)


class Approval(BaseModel):
    sha256: str = Field(min_length=64, max_length=64, pattern=r"^[a-f0-9]{64}$")


class ShotEdit(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    duration: int = Field(ge=4, le=15)
    environment: str = Field(min_length=1, max_length=3000)
    action: str = Field(min_length=1, max_length=3000)
    emotion: str = Field(min_length=1, max_length=1000)
    camera: str = Field(min_length=1, max_length=1000)
    dialogue: str = Field(default="", max_length=1000)
    narration: str = Field(default="", max_length=2000)
    preset: str = "MORNING"
    character_ids: list[str] = Field(default_factory=lambda: ["monu_v1"], min_length=1, max_length=8)


def validate_shot_characters(db, body):
    ids = body.character_ids
    if "monu_v1" not in ids or len(ids) != len(set(ids)):
        raise ValueError("Include Monu once and choose distinct supporting characters.")
    for identity in ids:
        db.character(identity)


class DryRunInput(BaseModel):
    environment_asset_id: str | None = None
    model: str = "MiniMax-H3"
    resolution: str = "768P"
    new_take: bool = False


class GenerateInput(DryRunInput):
    confirmation: str


class SettingsInput(BaseModel):
    max_generation_usd: float = Field(ge=0, le=10000, allow_inf_nan=False)


class ProjectInput(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    idea: str = Field(min_length=1, max_length=3000)
    genre: str = "Adventure"
    language: str = "Hindi"
    audience: str = "Family"
    ratio: str = "16:9"
    fps: Literal[24, 30] = 24
    duration: int = Field(default=30, ge=4, le=900)


class ExportInput(BaseModel):
    ratio: str = "16:9"
    dialogue_asset_id: str | None = None
    use_shot_tracks: bool = False


class StoryInput(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    idea: str = Field(min_length=1, max_length=3000)
    genre: str = "Adventure"
    language: str = "Hindi"
    audience: str = "Family"
    ratio: str = "16:9"
    fps: Literal[24, 30] = 24
    duration: int = Field(default=30, ge=4, le=900)
    confirm_text_submission: bool = False


class LocalStoryInput(StoryInput):
    duration: int = Field(default=30, ge=4, le=120)
    local_model: Literal["qwen2.5:1.5b", "qwen2.5:3b", "qwen2.5:7b", "llama3.2:3b", "llama3.2:1b"] = "qwen2.5:1.5b"


class MoveShot(BaseModel):
    direction: int


class SelectTake(BaseModel):
    job_id: str


class TakeReview(BaseModel):
    identity_checked: bool
    motion_checked: bool
    notes: str = Field(default="", max_length=2000)


class ContinuityNote(BaseModel):
    category: str
    entry: str = Field(min_length=1, max_length=2000)


class AnimationPlanInput(BaseModel):
    source_revision: str = Field(min_length=64, max_length=64)
    plan: AnimationPlan


class AnimationPlanRequest(BaseModel):
    model: Literal["qwen2.5:1.5b", "qwen2.5:3b", "qwen2.5:7b", "llama3.2:3b", "llama3.2:1b"] = "qwen2.5:1.5b"


class LocalRenderInput(BaseModel):
    rig_id: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    environment_asset_id: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    quality: Literal["preview", "final"] = "preview"
    environment_layers: dict[Literal["leaves", "grass", "clouds"], str] = Field(default_factory=dict)
    allow_large_working_space: bool = False


class ShotAudioInput(BaseModel):
    asset_id: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    role: Literal["narration", "dialogue", "effect", "music"]
    start_offset: float = Field(default=0, ge=0, le=15, allow_inf_nan=False)


class LocalVoiceInput(BaseModel):
    role: Literal["narration", "dialogue"] = "narration"
    voice: Literal["hf_alpha", "hm_omega"] = "hf_alpha"
    speed: float = Field(default=1.0, ge=0.7, le=1.3, allow_inf_nan=False)


def create_app(database: StudioDatabase | None = None) -> FastAPI:
    db = database or StudioDatabase()
    local_manager = LocalAnimationManager(db, ROOT)

    @asynccontextmanager
    async def lifespan(_app):
        local_manager.start()
        try:
            yield
        finally:
            local_manager.close()

    app = FastAPI(title="Monu AI Animation Studio", lifespan=lifespan)
    app.state.db = db
    app.state.local_manager = local_manager
    origins = {"http://127.0.0.1:5173", "http://localhost:5173",
               "http://127.0.0.1:8000", "http://localhost:8000"}
    app.add_middleware(CORSMiddleware, allow_origins=list(origins), allow_methods=["GET", "POST", "PUT"],
                       allow_headers=["Content-Type", "X-Monu-Client"])

    @app.middleware("http")
    async def local_origin_guard(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin not in origins:
            return JSONResponse({"detail": "Origin is not allowed."}, status_code=403)
        return await call_next(request)

    @app.exception_handler(ValueError)
    async def value_error_handler(_request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(KeyError)
    async def key_error_handler(_request, exc):
        return JSONResponse({"detail": str(exc).strip("'")}, status_code=404)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "style_id": STYLE_ID,
                "free_disk_gib": round(shutil.disk_usage(ROOT).free / 2**30, 1),
                "minimax_configured": bool(os.getenv("MINIMAX_API_KEY")),
                "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
                "character_approved": bool(db.character("monu_v1")["approved_sha256"])}

    @app.get("/api/projects")
    def projects():
        return db.projects()

    @app.get("/api/projects/{project_id}")
    def project(project_id: str):
        return db.project(project_id)

    @app.post("/api/projects")
    def create_project(body: ProjectInput):
        if body.ratio not in {"16:9", "9:16"}:
            raise ValueError("Choose landscape 16:9 or portrait 9:16.")
        data = {**DEMO_PROJECT, **body.model_dump(exclude={"duration"}), "style_id": STYLE_ID, "fps": body.fps,
                "synopsis": "", "continuity": "Use the approved character and environment references."}
        count = math.ceil(body.duration / 10)
        base, remainder = divmod(body.duration, count)
        shots = [{"title": f"Shot {index + 1}", "duration": base + (index < remainder), "environment": body.idea,
                  "action": "Describe Monu's visible action before generating.",
                  "emotion": "Curious and expressive.", "camera": "A gentle tracking shot.",
                  "dialogue": "", "preset": "MORNING", "character_ids": ["monu_v1"]}
                 for index in range(count)]
        return db.create_project(data, shots)

    @app.post("/api/stories/generate")
    def generate_story(body: StoryInput):
        if body.ratio not in {"16:9", "9:16"}:
            raise ValueError("Choose landscape 16:9 or portrait 9:16.")
        story = generate_screenplay({**body.model_dump(), "series_notes": db.notes()})
        data = {**DEMO_PROJECT, **body.model_dump(exclude={"duration", "confirm_text_submission"}),
                "title": story["title"], "synopsis": story["synopsis"], "continuity": story["continuity"],
                "next_episode_hook": story["next_episode_hook"], "style_id": STYLE_ID, "fps": body.fps}
        return db.create_project(data, story["shots"])

    @app.post("/api/stories/generate-local")
    def generate_local_story(body: LocalStoryInput):
        if body.ratio not in {"16:9", "9:16"}:
            raise ValueError("Choose landscape 16:9 or portrait 9:16.")
        story = generate_local_screenplay({**body.model_dump(), "series_notes": db.notes()}, body.local_model)
        data = {**DEMO_PROJECT, **body.model_dump(exclude={"duration", "confirm_text_submission", "local_model"}),
                "title": story["title"], "synopsis": story["synopsis"], "continuity": story["continuity"],
                "next_episode_hook": story["next_episode_hook"], "style_id": STYLE_ID, "fps": body.fps,
                "story_provider": "ollama", "story_model": body.local_model,
                "language_warnings": story.get("language_warnings", [])}
        return db.create_project(data, story["shots"])

    @app.put("/api/projects/{project_id}/shots/{shot_id}")
    def update_shot(project_id: str, shot_id: str, body: ShotEdit):
        validate_shot_characters(db, body)
        data = body.model_dump()
        compile_prompt(data, db.character("monu_v1"))
        return db.update_shot(project_id, shot_id, data)

    @app.post("/api/projects/{project_id}/shots")
    def add_shot(project_id: str, body: ShotEdit):
        validate_shot_characters(db, body)
        data = body.model_dump()
        compile_prompt(data, db.character("monu_v1"))
        return db.add_shot(project_id, data)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/move")
    def move_shot(project_id: str, shot_id: str, body: MoveShot):
        return db.move_shot(project_id, shot_id, body.direction)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/select-take")
    def select_take(project_id: str, shot_id: str, body: SelectTake):
        return db.select_take(project_id, shot_id, body.job_id)

    @app.get("/api/local-animation/capabilities")
    def animation_capabilities():
        godot_path = find_godot(ROOT)
        return {"supported_actions": list(SUPPORTED_ACTIONS), "supported_expressions": list(SUPPORTED_EXPRESSIONS),
                "godot_detected": bool(godot_path), "renderer_connected": bool(godot_path),
                "character_approved": bool(db.character("monu_v1")["approved_sha256"]),
                "limitations": ["Experimental 2D cutout animation", "Sparrow needs separate approved artwork", "Lip sync is approximate",
                                "Moving scenery needs separate approved artwork", "Review foot placement and motion"],
                "free_disk_gib": round(shutil.disk_usage(ROOT).free / 2**30, 1)}

    @app.get("/api/local-animation/rig-format")
    def rig_format():
        path = Path(__file__).resolve().parent.parent / "local_renderer/RIG_FORMAT.md"
        return Response(path.read_text(encoding="utf-8"), media_type="text/plain; charset=utf-8")

    @app.get("/api/local-voice/capabilities")
    def local_voice_capabilities():
        return voice_capabilities(ROOT)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/local-voice")
    def generate_local_voice(project_id: str, shot_id: str, body: LocalVoiceInput):
        return synthesize_local_voice(db, ROOT, project_id, shot_id, body.role, body.voice, body.speed)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/local-render/check")
    def check_local_render(project_id: str, shot_id: str, body: LocalRenderInput):
        request = local_manager.preflight(project_id, shot_id, body.rig_id, body.environment_asset_id, body.quality,
                                          environment_layer_ids=body.environment_layers)
        return {"width": request["width"], "height": request["height"], "fps": request["fps"],
                "estimated_working_bytes": request["estimated_working_bytes"], "submitted": False}

    @app.post("/api/projects/{project_id}/shots/{shot_id}/local-render")
    def start_local_render(project_id: str, shot_id: str, body: LocalRenderInput):
        return local_manager.submit(project_id, shot_id, body.rig_id, body.environment_asset_id, body.quality,
                                    body.allow_large_working_space, body.environment_layers)

    @app.post("/api/local-render-jobs/{job_id}/cancel")
    def cancel_local_render(job_id: str):
        return local_manager.cancel(job_id)

    @app.post("/api/local-render-jobs/{job_id}/retry")
    def retry_local_render(job_id: str):
        return local_manager.retry(job_id)

    @app.post("/api/local-render-jobs/{job_id}/pause")
    def pause_local_render(job_id: str):
        return local_manager.pause(job_id)

    @app.post("/api/local-render-jobs/{job_id}/resume")
    def resume_local_render(job_id: str):
        return local_manager.resume(job_id)

    @app.get("/api/projects/{project_id}/shots/{shot_id}/animation-plan")
    def get_animation_plan(project_id: str, shot_id: str):
        return db.animation_plan(project_id, shot_id)

    @app.put("/api/projects/{project_id}/shots/{shot_id}/animation-plan")
    def save_animation_plan(project_id: str, shot_id: str, body: AnimationPlanInput):
        return db.save_animation_plan(project_id, shot_id, body.source_revision, body.plan.model_dump(mode="json"))

    @app.post("/api/projects/{project_id}/shots/{shot_id}/animation-plan/generate")
    def make_animation_plan(project_id: str, shot_id: str, body: AnimationPlanRequest):
        project = db.project(project_id)
        shot = next((s for s in project["shots"] if s["id"] == shot_id), None)
        if not shot:
            raise KeyError("Shot not found.")
        result = generate_animation_plan(shot, body.model)
        # Return a reviewable draft without replacing an existing user-edited plan.
        return {"plan": result["plan"], "source_revision": shot["revision"], "stale": False,
                "draft": True, "repaired": result["repaired"], "timing_note": result["timing_note"]}

    @app.get("/api/projects/{project_id}/shots/{shot_id}/local-plan")
    def local_plan(project_id: str, shot_id: str):
        project = db.project(project_id)
        shot = next((s for s in project["shots"] if s["id"] == shot_id), None)
        if not shot:
            raise KeyError("Shot not found.")
        supporting = [db.character(identity) for identity in shot.get("character_ids", []) if identity != "monu_v1"]
        return {**compile_local_visual_prompt(shot, db.character("monu_v1"), supporting),
                "duration": shot["duration"], "source_revision": shot["revision"],
                "engine_connected": bool(find_godot(ROOT))}

    @app.post("/api/projects/{project_id}/shots/{shot_id}/import-local-video")
    async def import_local_video(project_id: str, shot_id: str, file: UploadFile = File(...),
                                 environment_asset_id: str = Form(...), source_revision: str = Form(...)):
        project = db.project(project_id)
        shot = next((s for s in project["shots"] if s["id"] == shot_id), None)
        if not shot:
            raise KeyError("Shot not found.")
        if shot["revision"] != source_revision:
            raise ValueError("The shot changed; review the local plan again.")
        supporting = [identity for identity in shot.get("character_ids", []) if identity != "monu_v1"]
        db.approved_series_references("monu_v1", environment_asset_id, supporting)
        if Path(file.filename or "").suffix.lower() != ".mp4":
            raise ValueError("Choose a silent MP4 video.")
        folder = ROOT / "outputs" / project_id / "clips"
        folder.mkdir(parents=True, exist_ok=True)
        name = uuid.uuid4().hex
        temporary = folder / f".{name}.part.mp4"
        destination = folder / f"{name}.mp4"
        size = 0
        try:
            with temporary.open("wb") as out:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > 250_000_000 or shutil.disk_usage(folder).free < len(chunk) + 2**30:
                        raise ValueError("File is too large or there is insufficient free disk space.")
                    out.write(chunk)
            validate_generated_video(temporary, int(shot["duration"]), full_decode=True)
            references = db.approved_series_references("monu_v1", environment_asset_id, supporting)
            temporary.replace(destination)
            return db.import_local_clip(project_id, shot_id, source_revision, destination, references)
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        finally:
            temporary.unlink(missing_ok=True)
            await file.close()

    @app.get("/api/series/monu/continuity")
    def series_notes():
        return db.notes()

    @app.get("/api/projects/{project_id}/audio-tracks")
    def list_shot_audio(project_id: str):
        return db.shot_audio(project_id)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/audio-tracks")
    def assign_shot_audio(project_id: str, shot_id: str, body: ShotAudioInput):
        asset = db.asset(body.asset_id)
        if asset["kind"] != "audio" or asset["purpose"] != "dialogue":
            raise ValueError("Choose an uploaded narration or dialogue recording.")
        path = Path(asset["path"]).resolve()
        if not path.is_relative_to((ROOT / "uploads").resolve()):
            raise ValueError("The recording is outside the local uploads folder.")
        db._require_unchanged(asset)
        info = inspect_asset(path, "dialogue")
        return db.set_shot_audio(project_id, shot_id, body.asset_id, body.role, body.start_offset, info["duration_seconds"])

    @app.post("/api/projects/{project_id}/audio-tracks/{track_id}/remove")
    def remove_shot_audio(project_id: str, track_id: str):
        return db.remove_shot_audio(project_id, track_id)

    @app.post("/api/series/monu/continuity")
    def add_series_note(body: ContinuityNote):
        return db.add_note(body.category, body.entry)

    @app.get("/api/characters")
    def characters():
        return db.characters()

    @app.put("/api/characters/{character_id}")
    def edit_character(character_id: str, body: CharacterEdit):
        return db.edit_supporting_character(character_id, body.description, body.personality)

    @app.post("/api/characters/{character_id}/reference")
    def character_reference(character_id: str, body: ReferenceSelection):
        db.set_character_reference(character_id, body.asset_id)
        if character_id == "monu_v1":
            sync_monu_manifest(ROOT, db.asset(body.asset_id), False)
        return db.character(character_id)

    @app.post("/api/characters/{character_id}/approve")
    def approve_character(character_id: str, body: Approval):
        db.approve_character(character_id, body.sha256)
        if character_id == "monu_v1":
            try:
                sync_monu_manifest(ROOT, db.asset(db.character(character_id)["asset_id"]), True)
            except (OSError, ValueError) as exc:
                db.clear_character_approval(character_id)
                raise ValueError("Could not save Monu's character manifest; approval was not recorded.") from exc
        return db.character(character_id)

    @app.get("/api/assets")
    def assets():
        return db.assets()

    @app.get("/api/characters/{character_id}/rigs")
    def character_rigs(character_id: str):
        db.character(character_id)
        return db.character_rigs(character_id)

    @app.post("/api/characters/{character_id}/rigs")
    async def upload_character_rig(character_id: str, file: UploadFile = File(...)):
        character = db.character(character_id)
        if character_id != "monu_v1" or not character["approved_sha256"]:
            raise ValueError("Approve Monu's character sheet before importing a layered rig.")
        if Path(file.filename or "").suffix.lower() != ".zip":
            raise ValueError("Choose a ZIP containing a rig manifest and transparent PNG layers.")
        folder = ROOT / "uploads" / "rigs"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (uuid.uuid4().hex + ".zip")
        size = 0
        try:
            with path.open("xb") as out:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_ARCHIVE or shutil.disk_usage(folder).free < len(chunk) + 2**30:
                        raise ValueError("Rig ZIP is too large or there is insufficient free disk space.")
                    out.write(chunk)
            manifest, _ = inspect_rig(path)
            return db.add_character_rig(character_id, Path(file.filename or "rig.zip").name, path, manifest)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        finally:
            await file.close()

    @app.get("/api/rigs/{rig_id}/preview")
    def character_rig_preview(rig_id: str):
        rig = db.character_rig(rig_id)
        db._require_unchanged(rig)
        _, preview = inspect_rig(Path(rig["path"]), make_preview=True)
        return Response(content=preview, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.get("/api/rigs/{rig_id}/layers/{layer_name}")
    def character_rig_layer(rig_id: str, layer_name: str):
        rig = db.character_rig(rig_id)
        db._require_unchanged(rig)
        manifest = rig["manifest"]
        if layer_name not in manifest["layers"]:
            raise HTTPException(404, "Rig layer not found.")
        with zipfile.ZipFile(rig["path"]) as archive:
            data = archive.read(manifest["layers"][layer_name]["file"])
        return Response(content=data, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.post("/api/rigs/{rig_id}/approve")
    def approve_character_rig(rig_id: str, body: Approval):
        rig = db.character_rig(rig_id)
        db._require_unchanged(rig, body.sha256)
        inspect_rig(Path(rig["path"]))
        return db.approve_character_rig(rig_id, body.sha256)

    @app.post("/api/assets")
    async def upload_asset(file: UploadFile = File(...), purpose: str = Form(...)):
        if purpose not in {"character", "environment", "sprite", "reference", "dialogue"}:
            raise ValueError("Choose a supported asset purpose.")
        suffix = Path(file.filename or "").suffix.lower()
        kind = CONTENT_TYPES.get(suffix, (None, None))[0]
        if not kind:
            raise ValueError("Unsupported asset format.")
        if purpose == "sprite" and (suffix != ".png" or kind != "image"):
            raise ValueError("Supporting animation artwork must be a transparent PNG.")
        folder = ROOT / "uploads"
        folder.mkdir(exist_ok=True)
        path = folder / (uuid.uuid4().hex + suffix)
        max_bytes = MEDIA_LIMITS[kind] if purpose != "dialogue" else 150_000_000
        size = 0
        try:
            with path.open("wb") as out:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > max_bytes or shutil.disk_usage(folder).free < len(chunk) + 2**30:
                        raise ValueError("File is too large or there is insufficient free disk space.")
                    out.write(chunk)
            metadata = inspect_asset(path, purpose)
            return db.add_asset(Path(file.filename or path.name).name, kind, purpose, path, metadata)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        finally:
            await file.close()

    @app.get("/api/assets/{asset_id}/file")
    def asset_file(asset_id: str):
        asset = db.asset(asset_id)
        path = Path(asset["path"]).resolve()
        if not path.is_relative_to((ROOT / "uploads").resolve()) or not path.is_file():
            raise HTTPException(404, "Asset file is missing.")
        return FileResponse(path)

    @app.post("/api/assets/{asset_id}/approve")
    def approve_asset(asset_id: str, body: Approval):
        db.approve_asset(asset_id, body.sha256)
        return db.asset(asset_id)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/dry-run")
    def shot_dry_run(project_id: str, shot_id: str, body: DryRunInput):
        return dry_run(db, project_id, shot_id, body.environment_asset_id, body.model, body.resolution, body.new_take)

    def settings_data():
        path = ROOT / "data/settings.json"
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
        try:
            default = float(os.getenv("MAX_GENERATION_USD", "0"))
        except ValueError:
            default = 0
        return {"max_generation_usd": max(0, default)}

    @app.get("/api/settings")
    def get_settings():
        return {**settings_data(), "model": "MiniMax-H3",
                "api_base": os.getenv("MINIMAX_API_BASE", "https://api.minimax.io"),
                "minimax_configured": bool(os.getenv("MINIMAX_API_KEY")),
                "gemini_configured": bool(os.getenv("GEMINI_API_KEY"))}

    @app.put("/api/settings")
    def update_settings(body: SettingsInput):
        path = ROOT / "data/settings.json"
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(body.model_dump(), indent=2), encoding="utf-8")
        tmp.replace(path)
        return get_settings()

    @app.get("/api/projects/{project_id}/jobs")
    def list_jobs(project_id: str):
        db.project(project_id)
        return db.jobs(project_id)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/generate")
    def generate(project_id: str, shot_id: str, body: GenerateInput):
        if not body.environment_asset_id:
            raise ValueError("Choose an approved environment image first.")
        budget = int((Decimal(str(settings_data()["max_generation_usd"])) * 100).to_integral_value(rounding=ROUND_DOWN))
        return start_job(db, project_id, shot_id, body.environment_asset_id, body.model, body.resolution,
                         budget, body.confirmation, body.new_take)

    @app.post("/api/jobs/{job_id}/resume")
    def resume(job_id: str):
        resume_job(db, job_id)
        return db.job(job_id)

    @app.get("/api/jobs/{job_id}/video")
    def job_video(job_id: str):
        job = db.job(job_id)
        path = Path(job.get("output_path") or "").resolve()
        if job["state"] != "completed" or not path.is_relative_to((ROOT / "outputs").resolve()) or not path.is_file():
            raise HTTPException(404, "Completed video not available.")
        return FileResponse(path, media_type="video/mp4")

    @app.post("/api/jobs/{job_id}/review")
    def review_clip(job_id: str, body: TakeReview):
        job = db.job(job_id)
        path = Path(job.get("output_path") or "").resolve()
        if not path.is_relative_to((ROOT / "outputs").resolve()) or not path.is_file():
            raise ValueError("The completed clip is missing.")
        return db.review_job(job_id, body.identity_checked, body.motion_checked, body.notes)

    @app.post("/api/projects/{project_id}/export")
    def export_project(project_id: str, body: ExportInput):
        project = db.project(project_id)
        if body.ratio != project.get("ratio"):
            raise ValueError("Create and compose a separate project for the requested aspect ratio.")
        clips = []
        for shot in project["shots"]:
            if not shot.get("selected_job_id"):
                raise ValueError("Every shot needs a completed, selected generation before export.")
            job = db.job(shot["selected_job_id"])
            if job["state"] != "completed" or not job["output_path"]:
                raise ValueError("A selected shot is not complete.")
            path = Path(job["output_path"]).resolve()
            if not path.is_relative_to((ROOT / "outputs").resolve()) or not path.is_file():
                raise ValueError("A selected clip is missing.")
            if not job.get("reviewed_sha256") or fingerprint(path) != job["reviewed_sha256"]:
                raise ValueError("Review each selected clip's identity and motion before export.")
            clips.append((path, int(shot["duration"])))
        dialogue = None
        if body.use_shot_tracks and body.dialogue_asset_id:
            raise ValueError("Choose either shot recordings or one complete dialogue track.")
        if body.dialogue_asset_id:
            asset = db.asset(body.dialogue_asset_id)
            if asset["kind"] != "audio" or asset["purpose"] != "dialogue":
                raise ValueError("Choose an uploaded dialogue audio asset.")
            db._require_unchanged(asset)
            dialogue = Path(asset["path"])
        tracks = []
        if body.use_shot_tracks:
            stored = db.shot_audio(project_id)
            if not stored:
                raise ValueError("Add narration or dialogue recordings to shots in Timeline first.")
            shot_positions = {}
            position = 0.0
            for shot in project["shots"]:
                shot_positions[shot["id"]] = (position, shot["duration"])
                position += shot["duration"]
            for track in stored:
                if track["stale"]:
                    raise ValueError("A shot changed since audio was assigned. Review and attach its recording again.")
                asset = db.asset(track["asset_id"])
                db._require_unchanged(asset, track["asset_sha256"])
                path = Path(asset["path"]).resolve()
                if not path.is_relative_to((ROOT / "uploads").resolve()):
                    raise ValueError("A recording is outside the local uploads folder.")
                current = inspect_asset(path, "dialogue")
                start, duration = shot_positions[track["shot_id"]]
                if track["start_offset"] + current["duration_seconds"] > duration + 0.001:
                    raise ValueError("A recording is longer than its shot. Review its timing.")
                tracks.append((path, start + track["start_offset"]))
        name = uuid.uuid4().hex + ".mp4"
        result = export_timeline(clips, ROOT / "outputs" / project_id / "exports" / name, body.ratio, dialogue,
                                 shot_tracks=tracks, fps=int(project.get("fps", 24)))
        return {**result, "url": f"/api/exports/{project_id}/{name}"}

    @app.get("/api/projects/{project_id}/subtitles.srt")
    def subtitles(project_id: str):
        text = subtitles_srt(db.project(project_id)["shots"], db.shot_audio(project_id))
        return Response(text, media_type="application/x-subrip; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="monu-dialogue-draft.srt"'})

    @app.get("/api/exports/{project_id}/{filename}")
    def export_file(project_id: str, filename: str):
        if not filename.endswith(".mp4") or not filename[:-4].isalnum():
            raise HTTPException(404, "Export not found.")
        db.project(project_id)
        path = (ROOT / "outputs" / project_id / "exports" / filename).resolve()
        if not path.is_relative_to((ROOT / "outputs").resolve()) or not path.is_file():
            raise HTTPException(404, "Export not found.")
        return FileResponse(path, media_type="video/mp4", filename=filename)

    frontend = ROOT / "frontend/dist"
    if frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app()
