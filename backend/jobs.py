"""Explicitly approved H3 submissions with durable recovery information."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from .catalog import load_monu_character
from .database import ROOT, StudioDatabase, confirmation_text
from .h3 import H3Error, MiniMaxH3Provider, SubmissionUnknown, build_payload, estimate_usd
from .media import validate_generated_video
from .prompt_compiler import compile_prompt

ACTIVE = threading.Lock()


def shot_request(db: StudioDatabase, project_id: str, shot_id: str, environment_id: str | None,
                 model="MiniMax-H3", resolution="768P", dry_run=False) -> tuple[dict, list[str]]:
    project = db.project(project_id)
    shot = next((s for s in project["shots"] if s["id"] == shot_id), None)
    if not shot:
        raise KeyError("Shot not found.")
    warnings = []
    refs = []
    try:
        character_ids = shot.get("character_ids", ["monu_v1"])
        if not isinstance(character_ids, list) or "monu_v1" not in character_ids:
            raise ValueError("Every Monu series shot must include Monu.")
        refs = db.approved_series_references("monu_v1", environment_id, [identity for identity in character_ids if identity != "monu_v1"])
    except (ValueError, KeyError) as exc:
        if not dry_run:
            raise
        warnings.append(str(exc))
    character = db.character("monu_v1")
    # Use the stored, reviewable description, rather than inventing a new design.
    supporting = [db.character(identity) for identity in shot.get("character_ids", []) if identity != "monu_v1"]
    prompt = compile_prompt(shot, character or load_monu_character(), refs, supporting)
    request_refs = []
    for ref in refs:
        request_refs.append({"kind": ref["kind"], "role": ref["role"], "path": ref["path"],
                             "sha256": ref["sha256"], "purpose": ref["purpose"]})
    request = {"model": model, "resolution": resolution, "duration": int(shot["duration"]),
               "ratio": project.get("ratio", "16:9"), "prompt": prompt,
               "references": request_refs, "generate_audio": False,
               "source_revision": shot["revision"]}
    estimate_usd(request)
    return request, warnings


def dry_run(db: StudioDatabase, project_id: str, shot_id: str, environment_id: str | None = None,
            model="MiniMax-H3", resolution="768P", new_take=False) -> dict:
    request, warnings = shot_request(db, project_id, shot_id, environment_id, model, resolution, dry_run=True)
    estimate = estimate_usd(request)
    return {"request": request, "estimated_usd": str(estimate),
            "confirmation": confirmation_text(project_id, shot_id, request, int(estimate * 100), new_take),
            "warnings": warnings, "submitted": False,
            "pricing_note": "Estimate from published rates reviewed 2026-12-24; verify current account pricing."}


def start_job(db: StudioDatabase, project_id: str, shot_id: str, environment_id: str,
              model: str, resolution: str, maximum_cents: int, confirmation: str,
              new_take=False) -> dict:
    if not os.getenv("MINIMAX_API_KEY"):
        raise H3Error("Set MINIMAX_API_KEY before submitting an H3 job.")
    request, _ = shot_request(db, project_id, shot_id, environment_id, model, resolution)
    # Check references and payload size before reserving budget or submitting.
    payload, _ = build_payload(request, [ROOT / "assets", ROOT / "uploads"])
    cents = int(estimate_usd(request) * 100)
    if not ACTIVE.acquire(blocking=False):
        raise H3Error("A generation job is already active; wait for it to finish.")
    try:
        job = db.reserve_job(project_id, shot_id, request, cents, maximum_cents, confirmation, new_take)
        worker = threading.Thread(target=_submit_and_poll, args=(db, job["id"], payload), daemon=True)
        worker.start()
        return job
    except Exception:
        ACTIVE.release()
        raise


def _submit_and_poll(db: StudioDatabase, job_id: str, payload: dict):
    try:
        provider = MiniMaxH3Provider()
        try:
            task_id = provider.submit(payload)
        except SubmissionUnknown as exc:
            db.update_job(job_id, state="submission_unknown", error=str(exc))
            return
        except H3Error as exc:
            db.update_job(job_id, state="failed", error=str(exc))
            return
        db.update_job(job_id, state="submitted", remote_task_id=task_id)
        _poll(db, job_id, provider)
    finally:
        ACTIVE.release()


def resume_job(db: StudioDatabase, job_id: str):
    job = db.job(job_id)
    if not job["remote_task_id"] or job["state"] not in {"submitted", "processing", "downloading", "validating"}:
        raise H3Error("This job has no resumable remote task ID; do not resubmit an unknown request.")
    if not os.getenv("MINIMAX_API_KEY"):
        raise H3Error("Set MINIMAX_API_KEY before resuming an H3 job.")
    if not ACTIVE.acquire(blocking=False):
        raise H3Error("A generation job is already active.")
    def work():
        try:
            _poll(db, job_id, MiniMaxH3Provider())
        finally:
            ACTIVE.release()
    threading.Thread(target=work, daemon=True).start()


def _poll(db: StudioDatabase, job_id: str, provider: MiniMaxH3Provider, timeout_seconds=7200):
    job = db.job(job_id)
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            task = provider.status(job["remote_task_id"])
        except H3Error as exc:
            db.update_job(job_id, state="processing", error=str(exc))
            return
        status = task["status"]
        if status in {"queued", "running"}:
            db.update_job(job_id, state="processing")
            time.sleep(10)
            continue
        if status in {"failed", "cancelled"}:
            db.update_job(job_id, state=status, error="The provider reported " + status + ".",
                          usage=task.get("usage"))
            return
        try:
            url = task.get("content", {}).get("url")
            if not url:
                raise H3Error("The successful task did not return a video URL.")
            output = ROOT / "outputs" / job["project_id"] / "clips" / f"{job_id}.mp4"
            db.update_job(job_id, state="downloading", usage=task.get("usage"))
            provider.download(url, output)
            db.update_job(job_id, state="validating")
            validate_generated_video(output, job["request"]["duration"], full_decode=True)
            db.update_job(job_id, state="completed", output_path=str(output), usage=task.get("usage"))
        except (H3Error, ValueError, OSError) as exc:
            # Keep the task ID for a safe re-download rather than resubmitting.
            db.update_job(job_id, state="processing", error=str(exc))
        return
    db.update_job(job_id, state="processing", error="Polling timed out; resume with the saved task ID.")
