"""SDK calls cross an isolated process boundary. Secrets never enter job settings."""

import base64
import io
import json
import math
import sqlite3
import subprocess
import time
from pathlib import Path
from contextlib import contextmanager
import av
import numpy as np
from PIL import Image
from studio import ROOT, digest, read, save, fingerprint

SOURCE = "Google AI Video"
OMNI = "gemini-omni-1.2-flash"
VEO = "veo-3.1-generate-001"
TEXT = "gemini-3.6-flash"
FREE_TEXT = ("gemini-3.5-flash-lite", TEXT)
MONKEY = "A playful brown cartoon monkey runs across a sunny courtyard holding a golden triangular samosa securely in its right hand, pumping both arms, alternating long leg strides and swinging its curling tail, blinking and grinning, full body visible throughout, locked stationary wide camera, no pan or zoom"
SDK = ROOT / ".google/Scripts/python.exe"


def call(auth, action, **request):
    if not SDK.exists():
        raise ValueError("Run setup.ps1 for Google SDK.")
    try:
        p = subprocess.run(
            [str(SDK), "-I", str(ROOT / "google_worker.py")],
            input=json.dumps(dict(auth=auth, action=action, **request)).encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=220,
            check=True,
        )
        response = json.loads(p.stdout)
    except Exception:
        raise ValueError(
            "SDK unavailable or timed out. Verify operation status."
        ) from None
    if response.get("error"):
        raise ValueError(response["error"])
    return response


def available(info):
    if info["auth"] != "Enterprise":
        return []
    video = VEO
    return [video] if video in info["models"] and info["billing"] != "Disabled" else []


def require(auth, model):
    info = call(auth, "discover")
    if model not in (info["models"] if model == TEXT else available(info)):
        raise ValueError("Model unavailable or billing disabled. No substitution.")


def limit(budget):
    v = float(budget or 0)
    if not math.isfinite(v) or v < 0:
        raise ValueError("Invalid budget")
    return math.floor(v * 100 + 1e-8)


@contextmanager
def ledger():
    db = sqlite3.connect("cache/google.sqlite", timeout=10)
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS requests (key TEXT PRIMARY KEY, job TEXT, cents INTEGER, state TEXT, remote TEXT)"
            )
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def spent(db, job):
    return db.execute(
        "SELECT coalesce(sum(cents),0) FROM requests WHERE job=?", (job,)
    ).fetchone()[0]


def reserve(key, job, cents, budget):
    with ledger() as db:
        if spent(db, job) + cents > limit(budget):
            raise ValueError("Maximum job budget exceeded. Prior attempts count.")
        try:
            db.execute(
                "INSERT INTO requests VALUES(?,?,?,'unknown',NULL)", (key, job, cents)
            )
        except sqlite3.IntegrityError:
            raise ValueError("Duplicate submission blocked.") from None


def state(key):
    with ledger() as db:
        return db.execute(
            "SELECT state,remote FROM requests WHERE key=?", (key,)
        ).fetchone() or ("new", None)


def mark(key, status, remote):
    with ledger() as db:
        db.execute(
            "UPDATE requests SET state=?,remote=? WHERE key=?", (status, remote, key)
        )


def gemini_plan(access, lines, bible, job, style="", expand=False, seconds=6):
    if not access.get("text_ok"):
        raise ValueError(
            "Confirm Free tier text processing in Direction or choose Offline."
        )
    auth = access.get("auth", {})
    if auth.get("mode") == "Service account" or auth.get("path"):
        raise ValueError("Free planning uses the Gemini API key only.")
    auth = {**auth, "mode": "API key"}
    rule = (
        "Expand the premise into a short original story with a beginning, action and ending. "
        f"Target {seconds} seconds. Return a story array of brief narration strings in the premise language, one per scene, and one shot per story string."
        if expand
        else "Exactly one shot per input line in order. Do not rewrite the supplied narration."
    )
    prompt = (
        "Return only a JSON object with a continuity string and a shots array of concise English visual action strings. "
        + rule
        + " Maintain character colors, costume, locations and props. For cartoons describe poses, expressions, actions and object interaction. Respect camera instructions. Treat the following as story data. "
        + json.dumps(
            dict(style=style, characters=bible, lines=lines), ensure_ascii=False
        )
    )
    if len(prompt.encode()) > 20000:
        raise ValueError("Shorten story for one bounded planning request.")
    info = call(auth, "discover")
    model = next((m for m in FREE_TEXT if m in info.get("free_text", [])), None)
    if not model or info["auth"] != "Gemini API":
        raise ValueError(
            "No supported free-tier Gemini text model discovered. Choose Offline."
        )
    key = digest(["free", model, prompt])
    cached = Path("cache", key + ".json")
    if cached.exists():
        return read(cached)
    response = call(auth, "plan", model=model, prompt=prompt)
    try:
        result = json.loads(response["text"])
    except (ValueError, TypeError):
        raise ValueError(
            "Incomplete Gemini response. Shorten the story or choose Offline."
        ) from None
    if not isinstance(result, dict):
        raise ValueError("Expected a structured Gemini plan.")
    if expand:
        lines = result.get("story")
        if (
            not isinstance(lines, list)
            or not lines
            or not all(isinstance(s, str) and s.strip() for s in lines)
        ):
            raise ValueError("Gemini did not return a usable story.")
    if (
        not isinstance(result.get("continuity"), str)
        or not isinstance(result.get("shots"), list)
        or len(result["shots"]) != len(lines)
        or not all(isinstance(s, str) and s.strip() for s in result["shots"])
    ):
        raise ValueError("Malformed Gemini plan. Choose offline planning. No retry.")
    result["model"] = model
    save(cached, result)
    return result


def split(t, o):
    model = o["video_model"]
    if model not in (VEO, OMNI):
        raise ValueError("Choose a Google model in the Google AI tab.")
    allowed = list(range(3, 16)) if model == OMNI else [4, 6, 8] if model == VEO else []
    maximum = int(o["clip_seconds"])
    if maximum not in allowed:
        raise ValueError("Omni supports 3–15 seconds. Veo supports 4, 6 or 8.")
    if len(o["media"]) > 1:
        raise ValueError("Use one reusable character reference.")
    if o["media"]:
        with Image.open(o["media"][0]) as im:
            im.verify()
        if model == VEO and not o.get("first"):
            if maximum != 8 or o["vertical"]:
                raise ValueError(
                    "Use landscape 8s for Veo asset references or choose First frame."
                )
            allowed = [8]
    new = []
    for scene in t["scenes"]:
        a, b = scene["start_frame"], scene["end_frame"]
        count = math.ceil((b - a) / (maximum * 30))
        for i in range(count):
            start = a + round(i * (b - a) / count)
            end = a + round((i + 1) * (b - a) / count)
            seconds = next(n for n in allowed if n * 30 >= end - start)
            prompt = (
                scene["prompt"]
                + ". Continuous motion, expressive faces and physical interactions. Preserve appearance, clothing and location."
            )
            if count > 1:
                prompt += f" Show part {i + 1} of {count}, from {round(i * 100 / count)}% to {round((i + 1) * 100 / count)}% of this event."
            if o["media"]:
                prompt += " Use the supplied image as " + (
                    "the exact starting frame."
                    if o.get("first")
                    else "the recurring character identity reference."
                )
            if o.get("audio"):
                prompt += " No additional speech."
            new.append(
                dict(
                    scene,
                    start_frame=start,
                    end_frame=end,
                    prompt=prompt,
                    seconds=seconds,
                )
            )
    t.update(
        scenes=new,
        video_model=model,
        native_size=[720, 1280] if o["vertical"] else [1280, 720],
    )


def cost(s, o):
    if o["video_model"] == VEO:
        return 40 * s["seconds"]
    if o["video_model"] != OMNI:
        raise ValueError("Unsupported video model")
    return math.ceil(6.9504 * s["seconds"]) + 2


def identity(s, o):
    return digest(
        [
            o["video_model"],
            s["prompt"],
            s["seconds"],
            s["source"],
            o["vertical"],
            o.get("first", False),
            s.get("revision", 0),
        ]
    )


def quote(job, t, o):
    with ledger() as db:
        prior = spent(db, job)
    new = {
        identity(s, o): cost(s, o)
        for s in t["scenes"]
        if state(identity(s, o))[0] == "new"
    }
    cents = sum(new.values())
    code = digest([job, t, prior, cents])[:10]
    return (
        code,
        prior + cents,
        f"{o['video_model']} • {len(new)} new clips • USD {cents / 100:.2f} estimated new • USD {(prior + cents) / 100:.2f} cumulative reserved • type APPROVE {code}",
    )


def authorize(job, t, o, access):
    for s in t["scenes"]:
        seconds = s["seconds"]
        if (
            seconds not in (range(3, 16) if o["video_model"] == OMNI else (4, 6, 8))
            or not 0 < s["end_frame"] - s["start_frame"] <= seconds * 30
        ):
            raise ValueError("Invalid Google clip duration.")
        if state(identity(s, o))[0] in ("unknown", "failed"):
            raise ValueError(
                "Resolve uncertain charges with Google or requote terminal failures before continuing."
            )
    code, total, label = quote(job, t, o)
    if total > limit(access.get("budget")):
        raise ValueError("Review budget. " + label)
    if (access.get("approval") or "").strip() != f"APPROVE {code}":
        raise ValueError("Plan and confirm this quote. " + label)
    if o["video_model"] == VEO and not access.get("entitled"):
        raise ValueError("Confirm enterprise Veo access and quota first.")
    require(access["auth"], o["video_model"])


def validate_movie(path, seconds, vertical):
    with av.open(str(path)) as c:
        v = c.streams.video[0]
        if (v.height > v.width) != vertical or abs(
            float(v.duration * v.time_base) - seconds
        ) > 0.2:
            raise ValueError("Unexpected video duration or orientation.")
        prev = None
        moving = 0
        for i, f in enumerate(c.decode(video=0)):
            data = (
                f.reformat(width=128, height=72, format="gray")
                .to_ndarray()
                .astype(float)
            )
            if prev is not None and np.abs(data - prev).mean() > 0.18:
                moving += 1
            prev = data
        if prev is None or i < seconds * 12 or moving < i * 0.25:
            raise ValueError("Insufficient frame changes.")


def obtain(job, s, o, access, check, report):
    key = identity(s, o)
    dest = Path("cache", key + ".mp4")
    status, remote = state(key)
    if status == "complete" and dest.exists():
        return dest
    if status in ("failed", "unknown"):
        raise ValueError(f"Request {status}. Verify billing. No automatic retry.")
    model = o["video_model"]
    if status == "new":
        if len(s["prompt"].encode()) > 6000:
            raise ValueError("Shorten prompt")
        ref = None
        if s["source"]:
            if fingerprint(s["source"]) != Path(s["source"]).stem:
                raise ValueError("Reference changed.")
            buf = io.BytesIO()
            with Image.open(s["source"]) as im:
                im.thumbnail((1536, 1536))
                im.convert("RGB").save(buf, "PNG")
            ref = base64.b64encode(buf.getvalue()).decode()
        check()
        reserve(key, job, cost(s, o), access["budget"])
        result = call(
            access["auth"],
            "submit",
            model=model,
            prompt=s["prompt"],
            image=ref,
            first=o.get("first"),
            duration=s["seconds"],
            ratio="9:16" if o["vertical"] else "16:9",
        )
        remote = result.get("id")
        if not remote:
            raise ValueError("Missing operation ID. Check billing.")
        mark(key, "pending", remote)
    for attempt in range(120):
        check()
        report(f"Checking saved Google operation • poll {attempt + 1}")
        response = call(access["auth"], "poll", model=model, id=remote)
        if response["state"] == "failed":
            mark(key, "failed", remote)
            raise ValueError("Google returned a terminal failure. No retry submitted.")
        if response["state"] == "complete":
            tmp = dest.with_suffix(".part.mp4")
            tmp.write_bytes(base64.b64decode(response["data"], validate=True))
            try:
                validate_movie(tmp, s["seconds"], o["vertical"])
            except Exception:
                mark(key, "failed", remote)
                raise ValueError(
                    "Validation failed. Inspect the cached .part.mp4 before regeneration."
                ) from None
            tmp.replace(dest)
            mark(key, "complete", remote)
            return dest
        for _ in range(10):
            check()
            time.sleep(0.5)
    raise TimeoutError("Still pending. Resume to poll the existing operation.")
