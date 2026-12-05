from pathlib import Path
from studio import CFG
from pipeline import Control, prepare, run
import argparse


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--text", default="")
    p.add_argument("--script", type=Path)
    p.add_argument("--audio")
    p.add_argument("--language", default="hi")
    p.add_argument("--media", nargs="+", default=[])
    p.add_argument("--model", choices=["Media", "SD", "LTX"], default="Media")
    p.add_argument("--profile", choices=CFG["profiles"], default="Draft")
    p.add_argument("--vertical", action="store_true")
    p.add_argument("--seconds", type=float, default=6)
    p.add_argument(
        "--gemini",
        action="store_true",
        help="Send text to the Free tier Gemini planner",
    )
    for k in ["qwen", "story", "reenact", "plan", "match"]:
        p.add_argument("--" + k, action="store_true")
    for k in ["bible", "style", "music", "opening", "closing", "brand", "resume"]:
        p.add_argument("--" + k)
    p.add_argument("--subs", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--transition", choices=["Crossfade", "Cut"], default="Crossfade")
    o = vars(p.parse_args())
    script = o.pop("script")
    if script:
        o["text"] = script.read_text(encoding="utf-8-sig")
    if o["language"] == "auto":
        o["language"] = None
    if not o["style"]:
        o.pop("style")
    c = Control()
    gemini = o.pop("gemini")
    if gemini and o["qwen"]:
        p.error("Select one planner")
    if gemini or o["story"] and not o["qwen"]:
        o["planner"] = "Gemini"
        if not gemini:
            p.error(
                "Use --story --gemini to allow sending the premise to Gemini, or --story --qwen for local expansion."
            )
    job = o.pop("resume") or prepare(o, c, dict(text_ok=gemini, auth={}))
    print("Job", job, "timeline", Path("outputs/clips", job, "timeline.json"))
    if not o["plan"]:
        print(run(job, c))


if __name__ == "__main__":
    main()
