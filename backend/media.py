"""Validate uploaded assets and inspect media with FFprobe."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import uuid
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .h3 import CONTENT_TYPES, MEDIA_LIMITS


def probe(path: Path) -> dict:
    executable = shutil.which("ffprobe")
    if not executable:
        raise ValueError("FFprobe is required to inspect media files.")
    try:
        result = subprocess.run([executable, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                                capture_output=True, check=True, timeout=30, text=True)
        return json.loads(result.stdout)
    except (subprocess.SubprocessError, ValueError) as exc:
        raise ValueError("Could not read media metadata with FFprobe.") from exc


def inspect_asset(path: Path, purpose: str) -> dict:
    path = Path(path)
    kind, _ = CONTENT_TYPES.get(path.suffix.lower(), (None, None))
    if not kind or not path.is_file() or path.stat().st_size <= 0:
        raise ValueError("Unsupported or empty media file.")
    if path.stat().st_size > MEDIA_LIMITS[kind] and purpose != "dialogue":
        raise ValueError("The file exceeds the H3 reference size limit.")
    if purpose in {"character", "environment", "sprite"} and kind != "image":
        raise ValueError("Character and environment references must be images.")
    if purpose == "dialogue" and kind != "audio":
        raise ValueError("Dialogue must be an audio file.")
    if kind == "image":
        try:
            with Image.open(path) as image:
                width, height = image.size
                if purpose == "sprite":
                    if image.format != "PNG" or image.mode != "RGBA" or not (256 <= width <= 5760 and 256 <= height <= 5760):
                        raise ValueError("A supporting animation layer must be a transparent RGBA PNG.")
                    image.load()
                    if image.getchannel("A").getextrema() in {(255, 255), (0, 0)}:
                        raise ValueError("A supporting animation layer needs visible artwork and transparency.")
                else:
                    image.verify()
        except (UnidentifiedImageError, OSError, SyntaxError) as exc:
            raise ValueError("The image is invalid or unreadable.") from exc
        if not (256 <= width <= 5760 and 256 <= height <= 5760 and 0.4 <= width / height <= 2.5):
            raise ValueError("Reference images must be 256–5760 pixels on each side with a supported aspect ratio.")
        return {"kind": kind, "width": width, "height": height, "size": path.stat().st_size}
    info = probe(path)
    streams = info.get("streams", [])
    wanted = next((stream for stream in streams if stream.get("codec_type") == kind), None)
    if not wanted:
        raise ValueError(f"No {kind} stream found in the uploaded file.")
    try:
        duration = float(info.get("format", {}).get("duration") or wanted.get("duration"))
    except (TypeError, ValueError):
        raise ValueError("Could not determine the media duration.") from None
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Media duration must be positive.")
    if purpose != "dialogue" and not 2 <= duration <= 15:
        raise ValueError("Reference audio and video clips must be 2–15 seconds long.")
    if kind == "video":
        width, height = wanted.get("width", 0), wanted.get("height", 0)
        if wanted.get("codec_name") not in {"h264", "hevc"}:
            raise ValueError("Reference video must use H.264 or H.265.")
        if not (256 <= width <= 5760 and 256 <= height <= 5760 and 0.4 <= width / height <= 2.5):
            raise ValueError("Reference video dimensions or aspect ratio are unsupported.")
    return {"kind": kind, "duration_seconds": duration, "codec": wanted.get("codec_name"),
            "size": path.stat().st_size}


def validate_generated_video(path: Path, expected_seconds: int, require_silent=True, full_decode=False) -> dict:
    info = probe(path)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video or not video.get("width") or not video.get("height"):
        raise ValueError("The generated file has no usable video stream.")
    if require_silent and any(s.get("codec_type") == "audio" for s in streams):
        raise ValueError("The provider returned unexpected audio in a silent-video request.")
    try:
        duration = float(info.get("format", {}).get("duration") or video.get("duration"))
    except (ValueError, TypeError):
        raise ValueError("The generated video duration could not be determined.") from None
    if not math.isfinite(duration) or abs(duration - expected_seconds) > 0.5:
        raise ValueError("The generated duration differs from the requested shot.")
    if full_decode:
        executable = shutil.which("ffmpeg")
        if not executable:
            raise ValueError("FFmpeg is required to verify the generated video.")
        try:
            subprocess.run([executable, "-nostdin", "-v", "error", "-xerror", "-i", str(path),
                            "-map", "0:v:0", "-f", "null", "-"],
                           capture_output=True, check=True, timeout=max(60, expected_seconds * 10))
        except (subprocess.SubprocessError, OSError) as exc:
            raise ValueError("The generated video could not be fully decoded.") from exc
    return {"duration_seconds": duration, "width": video["width"], "height": video["height"],
            "fps": video.get("avg_frame_rate"), "codec": video.get("codec_name")}


def export_timeline(clips: list[tuple[Path, int]], destination: Path, ratio: str,
                    dialogue: Path | None = None, shot_tracks: list[tuple[Path, float]] | None = None,
                    fps: int = 24) -> dict:
    """Render selected clips and place supplied speech at its original speed."""
    executable = shutil.which("ffmpeg")
    if not executable or not clips:
        raise ValueError("FFmpeg and at least one completed clip are required.")
    if ratio not in {"16:9", "9:16"} or fps not in {24, 30}:
        raise ValueError("Choose 16:9 or 9:16 export at 24 or 30 fps.")
    if dialogue and shot_tracks:
        raise ValueError("Choose either one complete dialogue track or per-shot audio tracks.")
    width, height = (1920, 1080) if ratio == "16:9" else (1080, 1920)
    total = sum(seconds for _, seconds in clips)
    if any(seconds <= 0 for _, seconds in clips):
        raise ValueError("Shot durations must be positive.")
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(destination.parent).free < 2**30:
        raise ValueError("At least 1 GiB of free space is needed for export.")
    args = [executable, "-nostdin", "-v", "error", "-y"]
    filters = []
    for index, (path, seconds) in enumerate(clips):
        validate_generated_video(path, seconds)
        args += ["-i", str(path)]
        filters.append(
            f"[{index}:v]trim=duration={seconds},setpts=PTS-STARTPTS,fps={fps},"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,format=yuv420p[v{index}]"
        )
    if dialogue:
        meta = inspect_asset(dialogue, "dialogue")
        if meta["duration_seconds"] > total + 0.04:
            raise ValueError("The dialogue is longer than the timeline; extend the timeline to preserve all speech.")
        args += ["-i", str(dialogue)]
    for path, offset in shot_tracks or []:
        metadata = inspect_asset(path, "dialogue")
        if not math.isfinite(offset) or offset < 0 or offset + metadata["duration_seconds"] > total + 0.001:
            raise ValueError("A speech track extends beyond the video; adjust its timing.")
        args += ["-i", str(path)]
    labels = "".join(f"[v{i}]" for i in range(len(clips)))
    filters.append(f"{labels}concat=n={len(clips)}:v=1:a=0[outv]")
    if shot_tracks:
        for index, (_, offset) in enumerate(shot_tracks):
            milliseconds = round(offset * 1000)
            filters.append(f"[{len(clips) + index}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                           f"adelay={milliseconds}:all=1[a{index}]")
        labels = "".join(f"[a{index}]" for index in range(len(shot_tracks)))
        if len(shot_tracks) == 1:
            filters.append(f"{labels}anull[outa]")
        else:
            filters.append(f"{labels}amix=inputs={len(shot_tracks)}:duration=longest:normalize=0,alimiter=limit=0.95:latency=1[outa]")
    args += ["-filter_complex", ";".join(filters), "-map", "[outv]"]
    if dialogue:
        args += ["-map", f"{len(clips)}:a:0", "-c:a", "aac", "-b:a", "192k"]
    elif shot_tracks:
        args += ["-map", "[outa]", "-c:a", "aac", "-b:a", "192k"]
    args += ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
             "-r", str(fps), "-movflags", "+faststart"]
    temporary = destination.with_name(f".{uuid.uuid4().hex}.part.mp4")
    try:
        args.append(str(temporary))
        proc = subprocess.run(args, capture_output=True, text=True, timeout=max(300, total * 20))
        if proc.returncode:
            raise ValueError("FFmpeg export failed: " + proc.stderr[-600:])
        info = validate_generated_video(temporary, total, require_silent=not (dialogue or shot_tracks))
        if (info["width"], info["height"]) != (width, height):
            raise ValueError("The export dimensions are incorrect.")
        if info["fps"] not in {str(fps), f"{fps}/1"}:
            raise ValueError("The export frame rate is incorrect.")
        if (dialogue or shot_tracks) and not any(stream.get("codec_type") == "audio" for stream in probe(temporary).get("streams", [])):
            raise ValueError("The export has no audio stream.")
        os.replace(temporary, destination)
        return {**info, "path": str(destination), "ratio": ratio}
    finally:
        temporary.unlink(missing_ok=True)


def subtitles_srt(shots: list[dict], tracks: list[dict] | None = None) -> str:
    """Create editable captions; use recording bounds where available, not word alignment."""
    def stamp(seconds):
        whole_ms = round(seconds * 1000)
        hours, whole_ms = divmod(whole_ms, 3_600_000)
        minutes, whole_ms = divmod(whole_ms, 60_000)
        whole_seconds, millis = divmod(whole_ms, 1000)
        return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{millis:03d}"

    cues = []
    position = 0
    for shot in shots:
        duration = int(shot["duration"])
        if duration <= 0:
            raise ValueError("Shot durations must be positive.")
        valid_tracks = [track for track in (tracks or []) if track.get("shot_id") == shot.get("id") and not track.get("stale")]
        if valid_tracks:
            for role in ("narration", "dialogue"):
                spoken = str(shot.get(role) or "").strip().replace("\r", " ").replace("\n", " ")
                if not spoken:
                    continue
                track = next((item for item in valid_tracks if item["role"] == role), None)
                start = position + (track["start_offset"] if track else 0)
                end = start + (track["duration"] if track else duration)
                cues.append((start, end, spoken))
        else:
            lines_for_shot = [str(shot.get(key) or "").strip().replace("\r", " ").replace("\n", " ") for key in ("narration", "dialogue")]
            spoken = "\n".join(line for line in lines_for_shot if line)
            if spoken:
                cues.append((position, position + duration, spoken))
        position += duration
    cues.sort(key=lambda cue: (cue[0], cue[1]))
    return "\n".join(f"{index}\n{stamp(start)} --> {stamp(end)}\n{spoken}\n"
                     for index, (start, end, spoken) in enumerate(cues, start=1))
