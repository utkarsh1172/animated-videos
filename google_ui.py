import gradio as gr
from pathlib import Path
import cloud
from studio import read, save, CFG


def credentials(mode, key, path, project, region):
    return dict(
        mode=mode,
        key=(key or "").strip(),
        path=(path or "").strip(),
        project=(project or "").strip(),
        region=(region or "").strip(),
    )


def discover(*fields):
    try:
        info = cloud.call(credentials(*fields), "discover")
        allowed = cloud.available(info)
        status = f"{info['auth']} connected • Billing {info['billing']} • Quota {info['quota']}. Catalog visibility does not guarantee prediction access."
        if info["auth"] == "Gemini API":
            text = ", ".join(info["free_text"]) or "No eligible text model"
            video = (
                "Omni 1.2 listed"
                if cloud.OMNI in info["video"]
                else "Omni 1.2 unavailable"
            )
            status = f"Gemini connected · {len(info['models'])} models · Free-tier text in preference order: {text}. {video} · video requires billing and is blocked. Remaining quota unknown."
        return status, info["models"], gr.update(choices=allowed, value=None)
    except Exception as exc:
        return str(exc), [], gr.update(choices=[], value=None)


def ollama():
    from local import api

    try:
        names = [m["name"] for m in api("11434/api/tags", timeout=3)["models"]]
        if CFG["qwen"] in names:
            return "Local Qwen ready"
    except Exception:
        pass
    return "Ollama or Qwen unavailable. Offline and Gemini planning remain selectable."


def load(job):
    if not job or not job.isalnum() or len(job) != 24:
        raise gr.Error("Choose a saved job")
    folder = Path("outputs/clips", job)
    if not (folder / "settings.json").is_file():
        raise gr.Error("Unknown job")
    return folder, read(folder / "timeline.json"), read(folder / "settings.json")


def shot_rows(t):
    return [
        [str(i + 1), s["text"], s["prompt"], s.get("effect", "")]
        for i, s in enumerate((t or {}).get("scenes", []))
    ]


def review(job, index, regenerate=False):
    folder, t, o = load(job)
    if o["model"] != cloud.SOURCE:
        raise gr.Error("Use a Google video job")
    if regenerate:
        if not 1 <= index <= len(t["scenes"]):
            raise gr.Error("Invalid shot")
        scene = t["scenes"][int(index) - 1]
        if cloud.state(cloud.identity(scene, o))[0] != "failed":
            raise gr.Error("Only confirmed failures can be queued again.")
        scene["revision"] = scene.get("revision", 0) + 1
        save(folder / "timeline.json", t)
    return cloud.quote(job, t, o)[2], t, shot_rows(t)


def preview(job, index):
    folder, t, o = load(job)
    pointer = folder / f"preview-{int(index)}.json"
    if not pointer.exists():
        raise gr.Error("No Google checkpoint for this shot")
    return str((folder / Path(read(pointer)["file"]).name).resolve())


def panel(ui, status, text_ok):
    with gr.Tab("Google AI"):
        gr.Markdown(
            "**Optional cloud processing** · Local sources stay offline with the Offline planner. Google receives the selected text and references. Background interactions use Google storage."
        )
        mode = gr.Radio(
            ["Auto", "API key", "Service account"], value="Auto", label="Authentication"
        )
        key = gr.Textbox(
            label="Optional key override • leave blank for .env", type="password"
        )
        path = gr.Textbox(
            label="External service account JSON path (outside this project)"
        )
        project = gr.Textbox(label="Cloud project ID")
        region = gr.Textbox(label="Cloud location", placeholder="us-central1")
        auth = [mode, key, path, project, region]
        button = gr.Button("Test connection and discover models")
        with gr.Accordion("Discovered model IDs", open=False):
            ids = gr.JSON()
        model = gr.Dropdown(
            [],
            value=None,
            label="Enterprise video only • Free tier blocks paid video",
        )
        ui.load(
            discover, auth, [status, ids, model], api_name=False, show_progress="hidden"
        )
        button.click(discover, auth, [status, ids, model], api_name=False)
        ref = gr.File(
            label="Reusable character reference",
            file_types=[".png", ".jpg", ".jpeg", ".webp"],
        )
        first = gr.Checkbox(label="Use as first frame instead of character guide")
        duration = gr.Slider(
            3, 15, value=4, step=1, label="Max clip seconds • Veo 4, 6 or 8"
        )
        gr.Markdown(
            "720p estimates in USD · Omni ≈ 0.07/s plus input · Enterprise Veo 3.1 with audio ≈ 0.40/s. API billing is separate from subscriptions. Free Gemini text quota depends on account."
        )
        budget = gr.Number(
            value=0, minimum=0, label="Maximum estimated job spend (USD)"
        )
        entitled = gr.Checkbox(label="I verified enterprise Veo access and quota")
        demo = gr.Button("Load monkey cartoon for local SD • no request")
    return [*auth, model, ref, first, duration, budget, text_ok, entitled], demo
