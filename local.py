import subprocess
import time
from pathlib import Path
from studio import CFG, digest, FF, fingerprint, read, ROOT, save
import requests
import io
from PIL import Image
from functools import lru_cache

client = requests.Session()
client.trust_env = False


def api(endpoint, payload=None, timeout=60, **kwargs):
    url = "http://127.0.0.1:" + endpoint
    r = client.request(
        "POST" if payload is not None or "files" in kwargs else "GET",
        url,
        json=payload,
        timeout=timeout,
        allow_redirects=False,
        **kwargs,
    )
    if r.status_code != 200:
        raise ValueError(r.text[:900])
    return r.json()


def qwen(instruction):
    name = CFG["qwen"]
    if (
        name not in [m["name"] for m in api("11434/api/tags")["models"]]
        or "cloud" in name
    ):
        raise ValueError("Install the local Qwen model first")
    return api(
        "11434/api/generate",
        dict(
            model=name,
            prompt=instruction,
            stream=False,
            keep_alive=0,
            options=dict(seed=CFG["seed"], temperature=0.25),
        ),
        600,
    )["response"].strip()


@lru_cache(maxsize=1)
def whisper():
    from faster_whisper import WhisperModel

    if not (ROOT / "models/base/model.bin").exists():
        raise FileNotFoundError("Run models.py --approve speech")
    return WhisperModel(
        str(ROOT / "models/base"),
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
        local_files_only=True,
    )


def transcribe(audio, lang):
    path = Path("cache") / (digest([fingerprint(audio), lang, "base-v1"]) + ".json")
    if not path.exists():
        segs, _ = whisper().transcribe(
            str(audio),
            language=lang,
            word_timestamps=True,
            beam_size=4,
            vad_filter=True,
        )
        words = [
            dict(
                start=w.start, end=w.end, text=w.word.strip(), confidence=w.probability
            )
            for s in segs
            for w in s.words or []
            if w.word.strip()
        ]
        if not words:
            raise ValueError("No speech detected. Check the narration or language.")
        save(path, words)
    return read(path)


def graph(prompt, kind, ref, vertical, seed):
    g = {}

    def add(key, node, **inputs):
        g[key] = dict(class_type=node, inputs=inputs)
        return [key, 0]

    video = kind == "LTX"
    ckpt = (
        "ltxv-2b-0.9.8-distilled.safetensors"
        if video
        else "v1-5-pruned-emaonly.safetensors"
    )
    if not Path("backend/models/checkpoints", ckpt).exists():
        raise FileNotFoundError(ckpt)
    model = add("1", "CheckpointLoaderSimple", ckpt_name=ckpt)
    vae = ["1", 2]
    clip = (
        add(
            "2",
            "CLIPLoader",
            clip_name="t5xxl_fp16.safetensors",
            type="ltxv",
            device="cpu",
        )
        if video
        else ["1", 1]
    )
    pos = add("3", "CLIPTextEncode", clip=clip, text=prompt)
    neg = add(
        "4",
        "CLIPTextEncode",
        clip=clip,
        text="letters, logos, watermark, distorted anatomy, illustration",
    )
    prefix = "ltx" if video else "sd"
    w, h = CFG[prefix + "_width"], CFG[prefix + "_height"]
    if vertical:
        w, h = h, w
    dims = dict(width=w, height=h, batch_size=1)
    if video:
        dims["length"] = CFG["ltx_frames"]
        if ref:
            buf = io.BytesIO()
            with Image.open(ref) as im:
                im.convert("RGB").save(buf, "PNG")
            name = api(
                "8188/upload/image",
                files={
                    "image": (fingerprint(ref) + ".png", buf.getvalue(), "image/png")
                },
            )["name"]
            img = add("5", "LoadImage", image=name)
            pos = add(
                "6",
                "LTXVImgToVideo",
                positive=pos,
                negative=neg,
                vae=vae,
                image=img,
                strength=0.9,
                **dims,
            )
            neg, latent = ["6", 1], ["6", 2]
        else:
            latent = add("6", "EmptyLTXVLatentVideo", **dims)
        pos = add("7", "LTXVConditioning", positive=pos, negative=neg, frame_rate=24.0)
        neg = ["7", 1]
        model = add(
            "8",
            "ModelSamplingLTXV",
            model=model,
            max_shift=2.05,
            base_shift=0.95,
            latent=latent,
        )
    else:
        latent = add("6", "EmptyLatentImage", **dims)
    samples = add(
        "9",
        "KSampler",
        model=model,
        positive=pos,
        negative=neg,
        latent_image=latent,
        seed=seed,
        steps=8 if video else CFG["sd_steps"],
        cfg=1.0 if video else 7.0,
        sampler_name="euler",
        scheduler="normal",
        denoise=1.0,
    )
    pixels = add("10", "VAEDecode", samples=samples, vae=vae)
    add("11", "PreviewImage", images=pixels)
    return g


def generate(prompt, kind, ref, vertical, seed, check):
    key = digest([prompt, kind, fingerprint(ref) if ref else None, vertical, seed, CFG])
    dst = Path("cache") / (key + (".mp4" if kind == "LTX" else ".png"))
    if dst.exists():
        return dst
    job = api("8188/prompt", {"prompt": graph(prompt, kind, ref, vertical, seed)})[
        "prompt_id"
    ]
    deadline = time.monotonic() + CFG.get("timeout_seconds", 7200)
    while True:
        try:
            check()
        except InterruptedError:
            api("8188/interrupt", {"prompt_id": job})
            raise
        history = api("8188/history/" + job).get(job)
        if history:
            break
        if time.monotonic() > deadline:
            api("8188/interrupt", {"prompt_id": job})
            raise TimeoutError("Local inference exceeded its time budget")
        time.sleep(1)
    if "11" not in history["outputs"]:
        raise RuntimeError(str(history["status"])[:900])
    items = history["outputs"]["11"]["images"]
    if len(items) != (1 if kind == "SD" else CFG["ltx_frames"]):
        raise RuntimeError("ComfyUI returned an incomplete frame sequence")
    frames = []
    for desc in items:
        r = client.get(
            "http://127.0.0.1:8188/view", params=desc, timeout=60, allow_redirects=False
        )
        r.raise_for_status()
        frames.append(r.content)
    tmp = dst.with_name(key + ".tmp" + dst.suffix)
    if kind == "SD":
        with Image.open(io.BytesIO(frames[0])) as im:
            im.save(tmp)
    else:
        subprocess.run(
            [
                FF,
                "-loglevel",
                "error",
                "-y",
                "-f",
                "image2pipe",
                "-framerate",
                "24",
                "-i",
                "-",
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                str(tmp),
            ],
            input=b"".join(frames),
            check=True,
        )
    tmp.replace(dst)
    return dst
