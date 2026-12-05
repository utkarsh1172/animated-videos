import os
import sys
import json
import hashlib
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ.update(
    GRADIO_ANALYTICS_ENABLED="False",
    HF_HUB_OFFLINE="1",
    TRANSFORMERS_OFFLINE="1",
    NO_PROXY="localhost,127.0.0.1,::1",
    GRADIO_TEMP_DIR=str(ROOT / "temp/gradio"),
    HF_HUB_DISABLE_TELEMETRY="1",
)

import offline  # noqa: F401
import yaml
import psutil
import av
import imageio_ffmpeg

CFG = yaml.safe_load(Path("config.yaml").read_text())
assert (
    CFG["fps"] == 30
    and CFG["retries"] >= 0
    and all(
        len(v) == 2 and all(x > 0 and x % 2 == 0 for x in v)
        for v in CFG["profiles"].values()
    )
)
FF = imageio_ffmpeg.get_ffmpeg_exe()
for folder in "models inputs/audio inputs/images inputs/scripts inputs/prompts outputs/clips outputs/images outputs/shorts outputs/final_videos assets/music assets/fonts assets/sound_effects cache logs temp".split():
    Path(folder).mkdir(parents=True, exist_ok=True)


def hardware():
    try:
        gpu = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader",
            ],
            timeout=4,
            text=True,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        gpu = "No GPU telemetry"
    m = psutil.virtual_memory()
    return f"{gpu} | CPU mode • RAM free {m.available / 2**30:.1f}/{m.total / 2**30:.1f} GiB • disk {shutil.disk_usage('.').free / 2**30:.0f} GiB free"


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:24]


def fingerprint(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def duration(path):
    with av.open(str(path)) as c:
        a = c.streams.audio[0]
        return float(
            a.duration * a.time_base if a.duration else c.duration / av.time_base
        )


def validate(path, frames, size, audio=True):
    with av.open(str(path)) as c:
        v = c.streams.video[0]
        if (
            (v.width, v.height) != tuple(size)
            or v.frames != frames
            or v.name != "h264"
            or v.average_rate != 30
        ):
            raise ValueError(f"Unexpected video metadata {v.frames} vs {frames}")
        if audio and (
            c.streams.audio[0].name != "aac" or abs(duration(path) - frames / 30) > 0.06
        ):
            raise ValueError("Audio duration or codec mismatch")
        next(c.decode(video=0))
    return str(Path(path).resolve())


if __name__ == "__main__":
    print(hardware(), sys.version, imageio_ffmpeg.get_ffmpeg_version())
