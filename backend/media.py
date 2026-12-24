"""Validate uploaded assets and inspect media with FFprobe."""

from __future__ import annotations

import json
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
    if purpose in {"character", "environment"} and kind != "image":
        raise ValueError("Character and environment references must be images.")
    if purpose == "dialogue" and kind != "audio":
        raise ValueError("Dialogue must be an audio file.")
    if kind == "image":
        try:
            with Image.open(path) as image:
                width, height = image.size
                image.verify()
        except (UnidentifiedImageError, OSError, ValueError) as exc:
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
    if duration <= 0:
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
    if abs(duration - expected_seconds) > 0.5:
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
                    dialogue: Path | None = None) -> dict:
    """Render selected clips at 24 fps without changing uploaded dialogue speed."""
    executable = shutil.which("ffmpeg")
    if not executable or not clips:
        raise ValueError("FFmpeg and at least one completed clip are required.")
    if ratio not in {"16:9", "9:16"}:
        raise ValueError("Choose 16:9 or 9:16 export.")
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
            f"[{index}:v]trim=duration={seconds},setpts=PTS-STARTPTS,fps=24,"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,format=yuv420p[v{index}]"
        )
    if dialogue:
        meta = inspect_asset(dialogue, "dialogue")
        if meta["duration_seconds"] > total + 0.04:
            raise ValueError("The dialogue is longer than the timeline; extend the timeline to preserve all speech.")
        args += ["-i", str(dialogue)]
    labels = "".join(f"[v{i}]" for i in range(len(clips)))
    filters.append(f"{labels}concat=n={len(clips)}:v=1:a=0[outv]")
    args += ["-filter_complex", ";".join(filters), "-map", "[outv]"]
    if dialogue:
        args += ["-map", f"{len(clips)}:a:0", "-c:a", "aac", "-b:a", "192k"]
    args += ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
             "-r", "24", "-movflags", "+faststart"]
    temporary = destination.with_name(f".{uuid.uuid4().hex}.part.mp4")
    try:
        args.append(str(temporary))
        proc = subprocess.run(args, capture_output=True, text=True, timeout=max(300, total * 20))
        if proc.returncode:
            raise ValueError("FFmpeg export failed: " + proc.stderr[-600:])
        info = validate_generated_video(temporary, total, require_silent=dialogue is None)
        if (info["width"], info["height"]) != (width, height):
            raise ValueError("The export dimensions are incorrect.")
        os.replace(temporary, destination)
        return {**info, "path": str(destination), "ratio": ratio}
    finally:
        temporary.unlink(missing_ok=True)


def subtitles_srt(shots: list[dict]) -> str:
    """Create editable shot-timed dialogue captions; timing is not word aligned."""
    def stamp(seconds):
        whole_ms = round(seconds * 1000)
        hours, whole_ms = divmod(whole_ms, 3_600_000)
        minutes, whole_ms = divmod(whole_ms, 60_000)
        whole_seconds, millis = divmod(whole_ms, 1000)
        return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{millis:03d}"

    lines = []
    position = 0
    index = 0
    for shot in shots:
        duration = int(shot["duration"])
        if duration <= 0:
            raise ValueError("Shot durations must be positive.")
        dialogue = str(shot.get("dialogue") or "").strip().replace("\r", " ").replace("\n", " ")
        if dialogue:
            index += 1
            lines.append(f"{index}\n{stamp(position)} --> {stamp(position + duration)}\n{dialogue}\n")
        position += duration
    return "\n".join(lines)
