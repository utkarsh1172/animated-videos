"""Online only. Pin revisions and verify each file before publication."""

import argparse
import hashlib
import subprocess
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
catalog = {
    "speech": (
        "SYSTRAN/faster-whisper-base",
        "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
        "models/base",
        {
            "config.json": (2309, "867cf1a0fece1394e01d55e287ba2f09a577c046"),
            "tokenizer.json": (2203239, "7818adb6de9fa3064d3ff81226fdd675be1f6344"),
            "vocabulary.txt": (459861, "c9074644d9d1205686f16d411564729461324b75"),
            "model.bin": (
                145217532,
                "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
            ),
        },
    ),
    "sd": (
        "stable-diffusion-v1-5/stable-diffusion-v1-5",
        "451f4fe16113bff5a5d2269ed5ad43b0592e9a14",
        "backend/models/checkpoints",
        {
            "v1-5-pruned-emaonly.safetensors": (
                4265146304,
                "6ce0161689b3853acaa03779ec93eafe75a02f4ced659bee03f50797806fa2fa",
            )
        },
    ),
    "ltx": (
        "Lightricks/LTX-Video",
        "8984fa25007f376c1a299016d0957a37a2f797bb",
        "backend/models/checkpoints",
        {
            "ltxv-2b-0.9.8-distilled.safetensors": (
                6340744492,
                "76aa8c4786af752fa6f951947129d5290c3c6c0b2fadcadea6b5e114ae2cad8f",
            )
        },
    ),
    "t5": (
        "comfyanonymous/flux_text_encoders",
        "6af2a98e3f615bdfa612fbd85da93d1ed5f69ef5",
        "backend/models/text_encoders",
        {
            "t5xxl_fp16.safetensors": (
                9787841024,
                "6e480b09fae049a72d2a8c5fbccb8d3e92febeb233bbe9dfe7256958a9167635",
            )
        },
    ),
}


def download(key):
    if key != "speech" and not (ROOT / "backend/main.py").exists():
        raise SystemExit("Run full setup.ps1 before fetching visual models")
    repo, rev, folder, files = catalog[key]
    for name, (size, digest) in files.items():
        dest = ROOT / folder / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        part = dest if dest.exists() else dest.with_suffix(".part")
        if not dest.exists() and (not part.exists() or part.stat().st_size < size):
            if shutil.disk_usage(ROOT).free < size + 2**30:
                raise OSError("Insufficient disk")
            subprocess.run(
                [
                    "curl.exe",
                    "-fsSL",
                    "--retry",
                    "3",
                    "-C",
                    "-",
                    "-o",
                    str(part),
                    f"https://huggingface.co/{repo}/resolve/{rev}/{name}",
                ],
                check=True,
            )
        with part.open("rb") as f:
            got = (
                hashlib.file_digest(f, "sha256").hexdigest()
                if len(digest) == 64
                else hashlib.sha1(f"blob {size}\0".encode() + f.read()).hexdigest()
            )
        if got != digest or part.stat().st_size != size:
            raise ValueError(f"Invalid file {part}, remove it and retry")
        if part != dest:
            part.replace(dest)
        print("Verified", name, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--approve", nargs="+", choices=list(catalog))
    args = p.parse_args()
    for key, (repo, rev, folder, files) in catalog.items():
        print(key, repo, sum(s for s, h in files.values()), "bytes")
    for key in args.approve or []:
        download(key)
