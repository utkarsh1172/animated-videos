import logging
import os
import threading
from pathlib import Path
from studio import CFG, ROOT, hardware, read, save
from pipeline import Control, LOCK, prepare, run
import gradio as gr
import queue
import cloud
import google_ui

ctrl = Control()


def revise(jobid, rows):
    if not jobid or len(jobid) != 24 or not jobid.isalnum():
        raise gr.Error("Plan a job first")
    if not LOCK.acquire(False):
        raise gr.Error("Stop the active render before editing")
    try:
        path = Path("outputs/clips", jobid, "timeline.json")
        timeline = read(path)
        if len(rows) != len(timeline["scenes"]):
            raise gr.Error("Keep one row per shot")
        for i, (scene, row) in enumerate(zip(timeline["scenes"], rows)):
            if str(row[0]) != str(i + 1) or not row[2].strip():
                raise gr.Error("Keep shot IDs in order and enter a prompt")
            scene["prompt"] = row[2].strip()
            scene["effect"] = row[3].strip()
        save(path, timeline)
        return timeline, "Prompts saved. Use Resume to render the revised timeline."
    finally:
        LOCK.release()


def set_state(state):
    ctrl.state = state
    return {
        "pause": "Pausing at next checkpoint",
        "run": "Running or idle",
        "cancel": "Cancellation requested",
    }[state]


def execute(
    action,
    jobid,
    text,
    script,
    audio,
    media,
    model,
    ratio,
    profile,
    seconds,
    style,
    bible,
    language,
    music,
    track,
    subs,
    transition,
    opening,
    closing,
    brand,
    qwen,
    story,
    reenact,
    match,
    mode,
    key,
    path,
    project,
    region,
    video_model,
    ref,
    first,
    clip_seconds,
    budget,
    text_ok,
    entitled,
    approval,
    progress=gr.Progress(),
):
    if not LOCK.acquire(False):
        raise gr.Error("A job is already running")
    ctrl.state = "run"
    events = queue.Queue()
    access = dict(
        auth=google_ui.credentials(mode, key, path, project, region),
        budget=budget,
        text_ok=text_ok,
        entitled=entitled,
        approval=approval,
    )

    def report(x, msg, clip=None):
        events.put((x, msg, clip))

    def worker():
        try:
            nonlocal jobid
            if action != "Resume":
                report(0.01, "Analyzing input")
                if script:
                    script_text = Path(script).read_text(encoding="utf-8-sig")
                else:
                    script_text = text
                o = dict(
                    text=script_text,
                    audio=audio,
                    media=media or [],
                    model=model,
                    vertical=ratio == "9:16",
                    profile=profile,
                    seconds=seconds,
                    style=style,
                    bible=bible,
                    language=None if language == "auto" else language,
                    music=track or ("Auto" if music == "Auto" else None),
                    subs=subs,
                    transition=transition,
                    opening=opening,
                    closing=closing,
                    brand=brand,
                    qwen=qwen == "Ollama",
                    planner=qwen,
                    story=story and qwen in ("Gemini", "Ollama"),
                    reenact=reenact,
                    match=match,
                )
                if model == cloud.SOURCE:
                    if video_model != cloud.VEO:
                        raise ValueError(
                            "Free tier excludes Google video. Choose SD, Media or LTX for local rendering."
                        )
                    if media:
                        raise ValueError(
                            "Use the Google AI reference field instead of Media uploads."
                        )
                    o.update(
                        video_model=video_model,
                        clip_seconds=int(clip_seconds),
                        first=first,
                        media=[ref] if ref else [],
                    )
                jobid = prepare(o, ctrl, access)
            if not jobid or not jobid.isalnum():
                raise ValueError("Enter a saved job ID")
            timeline = read(Path("outputs/clips", jobid, "timeline.json"))
            events.put(("plan", timeline, None))
            if action != "Plan":
                final = run(jobid, ctrl, report, access)
                events.put(("final", final, None))
        except Exception as e:
            logging.error("Job failed (%s)", type(e).__name__)
            report(0, "Stopped • " + str(e))
        finally:
            LOCK.release()
            events.put(None)

    threading.Thread(target=worker, daemon=True).start()
    log = []
    timeline = clip = final = None
    estimate = ""
    while True:
        event = events.get()
        if event is None:
            break
        x, msg, asset = event
        if x == "plan":
            timeline = msg
            msg = "Timeline ready • " + jobid
            if timeline.get("video_model"):
                estimate = cloud.quote(
                    jobid, timeline, read(Path("outputs/clips", jobid, "settings.json"))
                )[2]
        elif x == "final":
            final = msg
            msg = "Export complete"
        else:
            progress(x, desc=msg)
        if asset:
            clip = asset
        logging.info("%s %s", jobid, msg)
        log.append(str(msg))
        yield (
            jobid,
            timeline,
            clip,
            final,
            final,
            "\n".join(log[-12:]),
            google_ui.shot_rows(timeline),
            estimate,
        )


def dashboard():
    theme = gr.themes.Base(
        primary_hue="teal",
        neutral_hue="slate",
        font=["Segoe UI", "sans-serif"],
        font_mono=["Consolas", "monospace"],
    )
    with gr.Blocks(
        title="Cinematic Studio",
        theme=theme,
        css="""
    .gradio-container {max-width:1380px!important;margin:auto;background:#0b101a!important;padding:22px!important}
    #mast {background:linear-gradient(110deg,#123239,#121929);padding:24px;border-radius:16px}
    #mast h1 {font-size:30px;letter-spacing:-1px} body {background:#0b101a}
    """,
        js="()=>{document.body.classList.add('dark')} ",
        analytics_enabled=False,
    ) as ui:
        gr.Markdown(
            "# Cinematic Studio\nLOCAL EDITING  /  OPTIONAL GOOGLE VIDEO   ·   30 FPS   ·   H.264 + AAC",
            elem_id="mast",
        )
        status_google = gr.Textbox(
            label="Google AI • Free tier profile",
            value="Checking Gemini model catalog…",
            interactive=False,
        )
        gr.Markdown(
            "Gemini plans stories and prompts. SD, Media and LTX render locally. For private scripts choose Offline."
        )
        stats = gr.Markdown(hardware())
        gr.Timer(8).tick(hardware, outputs=stats, queue=False, show_progress="hidden")
        with gr.Row():
            with gr.Column(scale=5):
                with gr.Tab("Story"):
                    text = gr.Textbox(
                        label="Prompt or script",
                        lines=4,
                        placeholder="One sentence per shot. Narration takes priority.",
                    )
                    script = gr.File(label="UTF-8 script", file_types=[".txt"])
                    audio = gr.Audio(
                        label="Narration", sources=["upload"], type="filepath"
                    )
                    language = gr.Radio(
                        ["hi", "auto", "en"], value="hi", label="Speech language"
                    )
                    media = gr.File(
                        label="Ordered clips / images or LTX reference",
                        file_count="multiple",
                        file_types=["image", "video"],
                    )
                    match = gr.Checkbox(label="Match clips by descriptive filenames")
                with gr.Tab("Direction"):
                    style = gr.Dropdown(
                        [
                            "Expressive cartoon animation",
                            "Funny 3D character comedy",
                            "Photorealistic Indian cinema",
                            "Investigative documentary",
                            "Rainy Mumbai noir",
                            "Natural daylight",
                        ],
                        value="Photorealistic Indian cinema",
                        allow_custom_value=True,
                        label="Visual style",
                    )
                    bible = gr.Textbox(
                        label="Recurring characters and locations", lines=3
                    )
                    qwen = gr.Radio(
                        ["Offline", "Ollama", "Gemini"],
                        value="Gemini",
                        label="Scene planner",
                    )
                    localstatus = gr.Markdown()
                    gr.Button("Check local Qwen").click(
                        google_ui.ollama, outputs=localstatus
                    )
                    story = gr.Checkbox(
                        label="Expand premise into a story with the selected AI planner"
                    )
                    text_ok = gr.Checkbox(
                        label="Use my Free tier Gemini key for text and prompts. Sends the story or transcript to Google."
                    )
                    reenact = gr.Checkbox(label="Label imported reenactment")
                    transition = gr.Radio(
                        ["Crossfade", "Cut"], value="Crossfade", label="Transition"
                    )
                google_inputs, demo = google_ui.panel(ui, status_google, text_ok)
                with gr.Tab("Sound & titles"):
                    music = gr.Radio(
                        ["Off", "Auto"], value="Off", label="Local music library"
                    )
                    track = gr.File(
                        label="Licensed music override", file_types=["audio"]
                    )
                    subs = gr.Checkbox(value=True, label="Burn subtitles")
                    opening = gr.Textbox(label="Opening title")
                    closing = gr.Textbox(label="Closing title")
                    brand = gr.Textbox(label="Channel")
                model = gr.Radio(
                    ["Media", "SD", "LTX", cloud.SOURCE],
                    value="Media",
                    label="Source",
                )
                with gr.Row():
                    ratio = gr.Radio(["16:9", "9:16"], value="16:9", label="Canvas")
                    profile = gr.Dropdown(
                        list(CFG["profiles"]), value="Draft", label="Output size"
                    )
                seconds = gr.Slider(
                    1, 900, value=6, step=1, label="Seconds • narration overrides"
                )
                gr.Markdown(
                    "SD 512×320 · LTX 384×224 · HD and FullHD upscale generated sources."
                )
            with gr.Column(scale=6):
                final = gr.Video(label="Export", interactive=False)
                download = gr.File(label="Download MP4", interactive=False)
                jobid = gr.Textbox(
                    label="Saved job ID", placeholder="Paste a previous ID to resume"
                )
                estimate = gr.Textbox(
                    label="Google estimate • Plan first, then approve and Resume",
                    interactive=False,
                )
                approval = gr.Textbox(
                    label="Exact paid video confirmation • leave blank to block submission"
                )
                with gr.Row():
                    index = gr.Number(
                        value=1, minimum=1, precision=0, label="Google shot number"
                    )
                    show = gr.Button("Preview shot")
                    refresh = gr.Button("Refresh estimate")
                    retry = gr.Button("Requote failed shot")
                with gr.Row():
                    actions = [
                        gr.Button(
                            label,
                            variant="primary" if label == "Render" else "secondary",
                        )
                        for label in ("Plan", "Render", "Resume")
                    ]
                with gr.Row():
                    pause = gr.Button("Pause")
                    cont = gr.Button("Continue")
                    cancel = gr.Button("Cancel", variant="stop")
                status = gr.Markdown()
                logs = gr.Textbox(label="Activity", lines=5, interactive=False)
                rows = gr.Dataframe(
                    headers=["Shot", "Speech (reference)", "Visual prompt", "Effect"],
                    datatype="str",
                    type="array",
                    interactive=True,
                    wrap=True,
                    label="Review prompts before rendering",
                )
                save_button = gr.Button("Save prompts and effects")
                save_notice = gr.Markdown()
                with gr.Accordion("Frame timeline and word confidence", open=False):
                    timeline = gr.JSON(label="Shot timeline")
                save_button.click(revise, [jobid, rows], [timeline, save_notice])
                clip = gr.Video(label="Latest checkpoint", interactive=False)
                show.click(google_ui.preview, [jobid, index], clip)
                for button, regen in [(refresh, False), (retry, True)]:
                    button.click(
                        google_ui.review,
                        [jobid, index, gr.State(regen)],
                        [estimate, timeline, rows],
                        concurrency_id="render",
                        concurrency_limit=1,
                    )
                demo.click(
                    lambda: (
                        cloud.MONKEY,
                        "SD",
                        4,
                        "Funny 3D character comedy",
                        "Gemini",
                        False,
                        None,
                        None,
                        None,
                        None,
                        4,
                        False,
                        "",
                        "",
                        False,
                        "16:9",
                        "HD",
                        False,
                        "",
                        "",
                        False,
                    ),
                    outputs=[
                        text,
                        model,
                        seconds,
                        style,
                        qwen,
                        subs,
                        script,
                        audio,
                        media,
                        google_inputs[6],
                        google_inputs[8],
                        google_inputs[7],
                        approval,
                        bible,
                        story,
                        ratio,
                        profile,
                        match,
                        opening,
                        closing,
                        google_inputs[10],
                    ],
                )
        for b, name in zip(actions, ["Plan", "Render", "Resume"]):
            b.click(
                execute,
                [
                    gr.State(name),
                    jobid,
                    text,
                    script,
                    audio,
                    media,
                    model,
                    ratio,
                    profile,
                    seconds,
                    style,
                    bible,
                    language,
                    music,
                    track,
                    subs,
                    transition,
                    opening,
                    closing,
                    brand,
                    qwen,
                    story,
                    reenact,
                    match,
                    *google_inputs,
                    approval,
                ],
                [jobid, timeline, clip, final, download, logs, rows, estimate],
                api_name=False,
                concurrency_id="render",
                concurrency_limit=1,
            )
        for b, name in [(pause, "pause"), (cont, "run"), (cancel, "cancel")]:
            b.click(set_state, [gr.State(name)], status, queue=False)
    return ui


if __name__ == "__main__":
    logging.basicConfig(filename="logs/studio.log", level=logging.INFO, encoding="utf8")
    dashboard().queue().launch(
        server_name="127.0.0.1",
        server_port=int(os.getenv("STUDIO_PORT", "7860")),
        blocked_paths=[str(ROOT / ".env")],
        share=False,
        inbrowser=False,
        allowed_paths=[str(ROOT / "outputs")],
        show_error=False,
    )
