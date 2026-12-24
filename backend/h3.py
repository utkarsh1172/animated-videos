"""MiniMax-H3 V2 request validation and explicitly invoked HTTP transport.

No request is sent while building or estimating a task. Submission is never
automatically retried because an interrupted POST may already have been billed.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import shutil
import tempfile
import time
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from urllib.parse import quote, urlparse

import httpx

MODEL_CAPABILITIES = {
    "MiniMax-H3": {"resolutions": {"480P", "768P", "2K"}, "min_duration": 4},
    "MiniMax-H3-Highspeed": {"resolutions": {"480P", "768P"}, "min_duration": 4},
    "MiniMax-H3-Lite": {"resolutions": {"480P", "768P"}, "min_duration": 4},
}

# MiniMax published rates inspected on 2026-12-24. These are estimates, not a
# guarantee of current account charges; the first five input images are free.
PRICE_PER_SECOND = {
    ("MiniMax-H3", "480P"): Decimal("0.038"),
    ("MiniMax-H3", "768P"): Decimal("0.08"),
    ("MiniMax-H3", "2K"): Decimal("0.13"),
    ("MiniMax-H3-Highspeed", "480P"): Decimal("0.04"),
    ("MiniMax-H3-Highspeed", "768P"): Decimal("0.06"),
    ("MiniMax-H3-Lite", "480P"): Decimal("0.025"),
    ("MiniMax-H3-Lite", "768P"): Decimal("0.04"),
}
IMAGE_PRICE = {
    "MiniMax-H3": Decimal("0.04"),
    "MiniMax-H3-Highspeed": Decimal("0.03"),
    "MiniMax-H3-Lite": Decimal("0.02"),
}
RATIOS = {"adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"}
ROLES = {
    "first_frame": "image",
    "last_frame": "image",
    "reference_image": "image",
    "reference_video": "video",
    "reference_audio": "audio",
}
MEDIA_LIMITS = {"image": 30_000_000, "video": 50_000_000, "audio": 15_000_000}
CONTENT_TYPES = {
    ".jpg": ("image", "image/jpeg"), ".jpeg": ("image", "image/jpeg"),
    ".png": ("image", "image/png"), ".webp": ("image", "image/webp"),
    ".gif": ("image", "image/gif"), ".mp4": ("video", "video/mp4"),
    ".wav": ("audio", "audio/wav"), ".mp3": ("audio", "audio/mpeg"),
}


class H3Error(ValueError):
    """A request is invalid or a provider operation failed."""


class SubmissionUnknown(H3Error):
    """Submission may have reached the provider and must not be retried blindly."""


def fingerprint(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_request(request: dict) -> dict:
    """Validate the public request description without reading or sending media."""
    model = request.get("model", "MiniMax-H3")
    capability = MODEL_CAPABILITIES.get(model)
    if not capability:
        raise H3Error("Choose a supported H3 model; no replacement is selected automatically.")
    resolution = request.get("resolution", "768P")
    if resolution not in capability["resolutions"]:
        raise H3Error("The selected resolution is not supported by this model.")
    duration = request.get("duration")
    if isinstance(duration, bool) or not isinstance(duration, int) or not capability["min_duration"] <= duration <= 15:
        raise H3Error("H3 duration must be a whole number from 4 to 15 seconds.")
    prompt = request.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 7000:
        raise H3Error("Provide a non-empty H3 prompt of at most 7,000 characters.")
    if request.get("generate_audio", False) is not False:
        raise H3Error("This studio currently generates silent H3 video; attach approved dialogue during editing.")
    ratio = request.get("ratio", "16:9")
    if ratio not in RATIOS:
        raise H3Error("Unsupported aspect ratio.")
    refs = request.get("references") or []
    if not isinstance(refs, list) or len(refs) > 12:
        raise H3Error("A task may contain at most 12 reference files.")
    counts = {"image": 0, "video": 0, "audio": 0}
    roles = []
    for ref in refs:
        if not isinstance(ref, dict) or ref.get("role") not in ROLES:
            raise H3Error("Unknown reference role.")
        role = ref["role"]
        if ref.get("kind") != ROLES[role] or not ref.get("path"):
            raise H3Error("Reference role, media type or local path is invalid.")
        roles.append(role)
        counts[ref["kind"]] += 1
    if any(roles.count(role) > 1 for role in ("first_frame", "last_frame")):
        raise H3Error("Only one first frame and one last frame are supported.")
    frames = any(role in {"first_frame", "last_frame"} for role in roles)
    reference_mode = any(role.startswith("reference_") for role in roles)
    if frames and reference_mode:
        raise H3Error("Keyframe and reference modes cannot be combined in the same H3 request.")
    if counts["image"] > 9 or counts["video"] > 3 or counts["audio"] > 3:
        raise H3Error("Reference limits are nine images, three videos and three audio files.")
    if not refs and ratio == "adaptive":
        raise H3Error("Text-to-video needs an explicit aspect ratio.")
    if reference_mode and ratio == "adaptive" and model == "MiniMax-H3-Lite":
        raise H3Error("MiniMax-H3-Lite reference mode needs an explicit aspect ratio.")
    if frames and ratio != "adaptive":
        raise H3Error("Keyframe video uses the image aspect ratio; choose adaptive.")
    return {**request, "model": model, "resolution": resolution, "duration": duration,
            "prompt": prompt.strip(), "ratio": ratio, "references": refs, "generate_audio": False}


def _media_data_uri(ref: dict, allowed_roots: list[Path]) -> tuple[str, dict]:
    path = Path(ref["path"]).resolve(strict=True)
    roots = [Path(root).resolve() for root in allowed_roots]
    if not any(path.is_relative_to(root) for root in roots) or not path.is_file():
        raise H3Error("Reference files must be inside the studio asset or upload folders.")
    kind, content_type = CONTENT_TYPES.get(path.suffix.lower(), (None, None))
    if kind != ref["kind"]:
        raise H3Error("Unsupported reference file type.")
    size = path.stat().st_size
    if size <= 0 or size > MEDIA_LIMITS[kind]:
        raise H3Error(f"{kind.title()} reference exceeds the provider's file limit.")
    actual_hash = fingerprint(path)
    if ref.get("sha256") and ref["sha256"] != actual_hash:
        raise H3Error("A reference changed after it was selected; review it again.")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    metadata = {"kind": kind, "role": ref["role"], "sha256": actual_hash, "size": size}
    return f"data:{content_type};base64,{encoded}", metadata


def build_payload(request: dict, allowed_roots: list[Path]) -> tuple[dict, list[dict]]:
    """Build the documented V2 payload; return hashes separately for auditing."""
    request = validate_request(request)
    content = [{"type": "text", "text": request["prompt"]}]
    metadata = []
    for ref in request["references"]:
        data_uri, info = _media_data_uri(ref, allowed_roots)
        field = ref["kind"] + "_url"
        content.append({"type": field, field: {"url": data_uri}, "role": ref["role"]})
        metadata.append(info)
    payload = {"model": request["model"], "content": content, "resolution": request["resolution"],
               "duration": request["duration"], "ratio": request["ratio"], "generate_audio": False}
    if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > 64_000_000:
        raise H3Error("The encoded request exceeds MiniMax's 64 MB body limit.")
    return payload, metadata


def estimate_usd(request: dict) -> Decimal:
    """Conservative published-rate estimate; video reference duration must be known."""
    request = validate_request(request)
    refs = request["references"]
    video_seconds = Decimal("0")
    for ref in refs:
        if ref["kind"] == "video":
            value = ref.get("duration_seconds")
            if not isinstance(value, (int, float)) or not math.isfinite(value) or not 2 <= value <= 15:
                raise H3Error("Each reference video needs its verified duration for a cost estimate.")
            video_seconds += Decimal(str(value))
    if video_seconds > 15:
        raise H3Error("Reference video duration cannot exceed 15 seconds in total.")
    image_count = sum(ref["kind"] == "image" for ref in refs)
    rate = PRICE_PER_SECOND[(request["model"], request["resolution"])]
    total = rate * (Decimal(request["duration"]) + video_seconds)
    total += IMAGE_PRICE[request["model"]] * max(0, image_count - 5)
    return total.quantize(Decimal("0.01"), rounding=ROUND_CEILING)


class MiniMaxH3Provider:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, client: httpx.Client | None = None):
        self.api_key = api_key or os.getenv("MINIMAX_API_KEY", "")
        self.base_url = (base_url or os.getenv("MINIMAX_API_BASE", "https://api.minimax.io")).rstrip("/")
        parsed = urlparse(self.base_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise H3Error("MiniMax API base must be an HTTPS URL without credentials.")
        self.client = client or httpx.Client(timeout=30, follow_redirects=False)

    def _headers(self):
        if not self.api_key:
            raise H3Error("MINIMAX_API_KEY is not configured.")
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def submit(self, payload: dict) -> str:
        """Send once. Any ambiguous outcome is blocked from automatic resubmission."""
        try:
            response = self.client.post(self.base_url + "/v2/video_generation", headers=self._headers(), json=payload)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise SubmissionUnknown("Submission outcome unknown; reconcile the provider account before retrying.") from exc
        if response.status_code >= 500 or response.status_code in (408, 429):
            raise SubmissionUnknown(f"Provider returned HTTP {response.status_code}; verify whether a task was created before retrying.")
        if response.is_error:
            raise H3Error(f"H3 rejected the request (HTTP {response.status_code}).")
        try:
            task_id = response.json()["task_id"]
            if not isinstance(task_id, str) or not task_id.strip():
                raise ValueError()
            return task_id
        except (KeyError, ValueError, TypeError) as exc:
            raise SubmissionUnknown("The provider response has no task ID; verify the account before retrying.") from exc

    def status(self, task_id: str, attempts: int = 3, wait=time.sleep) -> dict:
        if not isinstance(task_id, str) or not task_id or len(task_id) > 128:
            raise H3Error("Invalid H3 task ID.")
        attempts = max(1, min(attempts, 3))
        for attempt in range(attempts):
            try:
                response = self.client.get(
                    self.base_url + "/v2/query/video_generation/" + quote(task_id, safe=""),
                    headers=self._headers(),
                )
                if response.status_code in (429, 500, 502, 503, 504) and attempt + 1 < attempts:
                    wait(min(2 ** attempt, 4))
                    continue
                if response.is_error:
                    raise H3Error(f"H3 status request failed (HTTP {response.status_code}).")
                try:
                    result = response.json()
                    task = result.get("task", result)
                except (ValueError, AttributeError) as exc:
                    raise H3Error("H3 returned an invalid task response; resume with the saved task ID.") from exc
                if not isinstance(task, dict) or task.get("status") not in {"queued", "running", "succeeded", "failed", "cancelled"}:
                    raise H3Error("H3 returned an unrecognized task status.")
                return task
            except (httpx.TimeoutException, httpx.TransportError):
                if attempt + 1 >= attempts:
                    raise H3Error("Status is temporarily unavailable; resume polling using the saved task ID.") from None
                wait(min(2 ** attempt, 4))
        raise H3Error("Status is temporarily unavailable; resume with the saved task ID.")

    def download(self, url: str, destination: Path, min_free_bytes: int = 2**30) -> Path:
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise H3Error("The video download URL must be HTTPS.")
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(destination.parent).free < min_free_bytes:
            raise H3Error("Not enough free storage to download the clip.")
        tmp_name = None
        try:
            with self.client.stream("GET", url, headers={}) as response:
                if response.status_code != 200:
                    raise H3Error(f"Video download failed (HTTP {response.status_code}).")
                length = int(response.headers.get("content-length", "0") or 0)
                if length and shutil.disk_usage(destination.parent).free < length + min_free_bytes:
                    raise H3Error("Not enough free storage for the clip and working space.")
                with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".h3-", suffix=".part", delete=False) as out:
                    tmp_name = out.name
                    for chunk in response.iter_bytes():
                        if shutil.disk_usage(destination.parent).free < min_free_bytes + len(chunk):
                            raise H3Error("Download stopped because disk space is low.")
                        out.write(chunk)
            Path(tmp_name).replace(destination)
            return destination
        except httpx.HTTPError as exc:
            raise H3Error("Video download was interrupted; resume using the saved task ID.") from exc
        finally:
            if tmp_name:
                Path(tmp_name).unlink(missing_ok=True)
