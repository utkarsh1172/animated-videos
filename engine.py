"""Wrap the unmodified ComfyUI distribution with the same network policy as the editor."""

import sys
import runpy
import os
from pathlib import Path
import offline  # noqa: F401

if __name__ == "__main__":
    folder = Path(__file__).resolve().parent / "backend"
    sys.path.insert(0, str(folder))
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1"
    )
    runpy.run_path(str(folder / "main.py"), run_name="__main__")
