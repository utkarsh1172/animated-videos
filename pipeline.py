import shutil
import time
from pathlib import Path
from studio import CFG, digest, fingerprint, read, save, validate
from planner import plan
from local import generate
from editor import motion, transition, finish
import threading
import cloud

LOCK = threading.Lock()


class Control:
    def __init__(self):
        self.state = "run"

    def check(self):
        while self.state == "pause":
            time.sleep(0.3)
        if self.state == "cancel":
            raise InterruptedError("Cancelled. Completed clips retained.")


def prepare(options, ctrl, access=None):
    o = dict(model="Media", profile="Draft", vertical=False, media=[])
    o.update(options)
    if o.get("planner") == "Gemini":
        o["planning_version"] = "free-v1"
    o["labels"] = [Path(x).stem for x in o["media"]]
    # Durable copies prevent Gradio cache cleanup from breaking resume.
    for field in ["audio", "music", "media"]:
        values = o["media"] if field == "media" else [o.get(field)]
        paths = []
        for name in values:
            if not name or name == "Auto":
                paths.append(name)
                continue
            src = Path(name)
            if not src.is_file():
                raise FileNotFoundError(name)
            target = Path("cache") / (fingerprint(src) + src.suffix.lower())
            if not target.exists():
                if shutil.disk_usage(".").free < src.stat().st_size + 2**30:
                    raise OSError("Insufficient disk space")
                tmp = target.with_suffix(".copy")
                shutil.copyfile(src, tmp)
                tmp.replace(target)
            paths.append(str(target))
        o[field] = paths if field == "media" else paths[0]
    job = Path("outputs/clips") / digest([o, CFG, 2])
    if not (job / "timeline.json").exists():
        t = plan(o, ctrl.check, access, job.name)
        if o["model"] == cloud.SOURCE:
            cloud.split(t, o)
        job.mkdir(exist_ok=True)
        if o["model"] in ("SD", "LTX"):
            prefix = o["model"].lower()
            dims = [CFG[prefix + "_width"], CFG[prefix + "_height"]]
            t["native_size"] = dims[::-1] if o["vertical"] else dims
        dims = CFG["profiles"][o["profile"]]
        t["export_size"] = dims[::-1] if o["vertical"] else dims
        save(job / "settings.json", o)
        save(job / "timeline.json", t)
    return job.name


def run(jobid, ctrl, report=print, access=None):
    if not jobid.isalnum() or len(jobid) != 24:
        raise ValueError("Invalid job ID")
    job = Path("outputs/clips") / jobid
    t = read(job / "timeline.json")
    o = read(job / "settings.json")
    scenes = t["scenes"]
    if not scenes or any(s["source"] and s["source"] not in o["media"] for s in scenes):
        raise ValueError("Only assets imported for this job may be used")
    size = CFG["profiles"][o["profile"]][:: -1 if o["vertical"] else 1]
    total = round(t["seconds"] * 30)
    if (
        scenes[0]["start_frame"] != 0
        or scenes[-1]["end_frame"] != total
        or any(a["end_frame"] != b["start_frame"] for a, b in zip(scenes, scenes[1:]))
    ):
        raise ValueError("Timeline must be contiguous")
    if shutil.disk_usage(".").free < 2**30 + total * size[0] * size[1] * 0.08:
        raise OSError("Low disk space")
    out = Path("outputs/shorts" if o["vertical"] else "outputs/final_videos") / (
        jobid + ".mp4"
    )
    clips = []
    google = o["model"] == cloud.SOURCE
    if google:
        cloud.authorize(jobid, t, o, access or {})
    dialogue = []
    prev = None
    temp = job / "working.mp4"
    try:
        for i, s in enumerate(scenes):
            ctrl.check()
            n = s["end_frame"] - s["start_frame"]
            if n < 1:
                raise ValueError("Invalid scene length")
            if google:
                src = cloud.obtain(
                    jobid,
                    s,
                    o,
                    access,
                    ctrl.check,
                    lambda msg: report(i / len(scenes), msg, None),
                )
                dialogue.append((src, n))
            key = digest([s, o["model"], size, CFG, i])
            raw = job / (key + ".mp4")
            for attempt in range(CFG["retries"] + 1):
                try:
                    report(
                        i / len(scenes),
                        f"Shot {i + 1}/{len(scenes)} • attempt {attempt + 1}",
                        None,
                    )
                    if raw.exists():
                        try:
                            validate(raw, n, size, False)
                        except Exception:
                            raw.unlink()
                    if not raw.exists():
                        if not google:
                            src = Path(s["source"]) if s["source"] else None
                        if not google and o["model"] != "Media":
                            src = generate(
                                s["prompt"],
                                o["model"],
                                src,
                                o["vertical"],
                                CFG["seed"] + i,
                                ctrl.check,
                            )
                        motion(src, n, size, i, temp, ctrl.check)
                        temp.replace(raw)
                    result = raw
                    if (
                        prev
                        and n >= 6
                        and o.get("transition", "Crossfade") == "Crossfade"
                    ):
                        result = job / (digest([prev[0].name, key]) + ".mp4")
                        if result.exists():
                            try:
                                validate(result, n, size, False)
                            except Exception:
                                result.unlink()
                        if not result.exists():
                            transition(prev, raw, n, size, temp, ctrl.check)
                            temp.replace(result)
                    validate(result, n, size, False)
                    break
                except InterruptedError:
                    raise
                except Exception as exc:
                    report(i / len(scenes), str(exc), None)
                    if attempt == CFG["retries"]:
                        raise
            clips.append(result)
            if google:
                save(job / f"preview-{i + 1}.json", {"file": result.name})
            prev = raw, n
            report(
                (i + 1) / (len(scenes) + 1),
                f"Checkpoint {i + 1}",
                str(result.resolve()),
            )
        ctrl.check()
        report(0.95, "Mixing audio and exporting", None)
        voice = job / "dialogue.wav"
        if dialogue and not o.get("audio"):
            from editor import dialogue_track

            dialogue_track(dialogue, voice, ctrl.check)
            o["audio"] = str(voice)
        finish(t, o, clips, size, job, temp, ctrl.check)
        temp.replace(out)
        report(1, "Validated H.264 / AAC", None)
        return str(out.resolve())
    finally:
        temp.unlink(missing_ok=True)
        (job / "dialogue.wav").unlink(missing_ok=True)
