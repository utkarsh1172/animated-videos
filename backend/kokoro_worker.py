"""Run the explicitly installed Kokoro Hindi model offline in a separate process."""

import json
import re
import sys
import wave
from pathlib import Path


def segments(text: str, limit: int = 120) -> list[str]:
    """Split long speech without dropping or inventing words."""
    units = re.split(r"(?<=[।!?])\s*", text.strip())
    result = []
    for unit in units:
        if not unit.strip():
            continue
        current = ""
        for word in unit.split():
            if len(word) > limit:
                raise ValueError("A word is too long to synthesize safely.")
            candidate = (current + " " + word).strip()
            if len(candidate) > limit:
                result.append(current)
                current = word
            else:
                current = candidate
        if current:
            result.append(current)
    return result


def main():
    request = json.load(sys.stdin)
    directory = Path(request["model_dir"])
    voice_path = directory / "voices" / (request["voice"] + ".pt")
    model_path = directory / "kokoro-v1_0.pth"
    config_path = directory / "config.json"
    text = request["text"].strip()
    if request["voice"] not in {"hf_alpha", "hm_omega"} or not text or len(text) > 2000:
        raise ValueError("Choose a supported local Hindi voice and non-empty text.")
    chunks = segments(text)
    if not chunks:
        raise ValueError("There is no speech to synthesize.")

    # Configure the project-local eSpeak library before Kokoro imports it.
    import espeakng_loader
    from phonemizer.backend.espeak.wrapper import EspeakWrapper

    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    EspeakWrapper.set_data_path(espeakng_loader.get_data_path())

    import numpy as np
    import torch
    from kokoro import KModel, KPipeline

    torch.set_num_threads(4)
    model = KModel(repo_id="hexgrad/Kokoro-82M", config=str(config_path), model=str(model_path)).to("cpu").eval()
    pipeline = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M", model=model, device="cpu")
    voice = torch.load(voice_path, map_location="cpu", weights_only=True)
    samples = 0
    with wave.open(request["output"], "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(24000)
        for chunk in chunks:
            generated = False
            for result in pipeline(chunk, voice=voice, speed=float(request["speed"])):
                if result.audio is None:
                    continue
                audio = result.audio.detach().cpu().numpy()
                if not np.isfinite(audio).all():
                    raise ValueError("The local voice produced invalid audio.")
                pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")
                samples += len(pcm)
                output.writeframes(pcm.tobytes())
                generated = True
            if not generated:
                raise ValueError("The local voice could not synthesize a sentence.")
    if samples == 0:
        raise ValueError("The local voice produced no audio.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Local voice failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
