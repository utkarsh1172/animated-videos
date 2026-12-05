import re
from local import qwen, transcribe
from studio import duration


def groups(words):
    group = []
    for w in words:
        if group and (
            w["start"] - group[-1]["end"] > 0.65
            or (
                w["start"] - group[0]["start"] > 2
                and w["text"].lower()
                in (
                    "लेकिन",
                    "फिर",
                    "अचानक",
                    "तभी",
                    "meanwhile",
                    "then",
                    "but",
                    "phir",
                    "lekin",
                )
            )
        ):
            yield group
            group = []
        group.append(w)
        if (
            re.search(r"[।.!?;]$", w["text"])
            or (w["end"] - group[0]["start"] >= 6 and w["text"].endswith(","))
            or w["end"] - group[0]["start"] >= 10
        ):
            yield group
            group = []
    if group:
        yield group


def theme(text):
    for mood, pattern in dict(
        horror="खून|भूत|डर|ghost|terror|भयानक",
        investigation="जांच|जाँच|पुलिस|detective|police",
        emotional="आँसू|रोने|दुख|दर्द|tears|sad",
        reveal="खुलासा|अचानक|reveal|suddenly",
        mystery="रात|रहस्य|night|mystery",
    ).items():
        if re.search(pattern, text, re.I):
            return mood
    return "documentary"


def select_assets(lines, labels, paths):
    """Match descriptive clip filenames. Never guess when a scene has no matching evidence."""
    stop = set(
        "a the and in of an is at to on from with for है एक के में और का की से पर को था".split()
    )

    def tokens(text):
        return (
            set(
                re.findall(
                    r"[a-z0-9]+|[\u0900-\u097f]+", text.lower().replace("।", " ")
                )
            )
            - stop
        )

    tags = [tokens(label) for label in labels]
    chosen = []
    for line in lines:
        matches = [
            (len(tokens(line) & tag), i)
            for i, tag in enumerate(tags)
            if paths[i] not in chosen
        ]
        if not matches or max(matches)[0] == 0:
            raise ValueError(
                "No unused filename matches this line. Rename the clip or use ordered mode. "
                + line
            )
        best = max(score for score, i in matches)
        candidates = [i for score, i in matches if score == best]
        if len(candidates) > 1:
            raise ValueError("Ambiguous filenames for " + line)
        chosen.append(paths[candidates[0]])
    return chosen


def environment(line):
    for tag, pattern in {
        "rain": "rain|बारिश|बरसात",
        "train": "railway|train|रेल|ट्रेन",
        "sea": "ocean|beach|sea shore|समुद्र",
        "street": "traffic|street|सड़क",
        "forest": "forest|जंगल",
    }.items():
        if re.search(pattern, line, re.I):
            return tag
    return ""


def plan(o, check, access=None, job=None):
    import cloud

    gemini = o.get("planner") == "Gemini"
    generated = None
    if o.get("qwen") or (o.get("story") and not gemini):
        from local import api
        from studio import CFG

        try:
            if CFG["qwen"] not in [
                m["name"] for m in api("11434/api/tags", timeout=3)["models"]
            ]:
                raise ValueError()
        except Exception:
            raise ValueError(
                "Ollama or Qwen unavailable. Select Offline or Gemini in Direction."
            ) from None
    text = o.get("text", "").strip()
    audio = o.get("audio")
    media = o.get("media", [])
    words = []
    if audio:
        seconds = duration(audio)
        words = transcribe(audio, o.get("language", "hi"))
        parts = list(groups(words))
        lines = [" ".join(w["text"] for w in p) for p in parts]
        starts = [0] + [round(p[0]["start"] * 30) for p in parts[1:]]
    else:
        if o.get("story") and not gemini:
            text = qwen(
                "Write a short film as one concrete visual sentence per line, no commentary. Premise: "
                + text
            )
        lines = [s.strip() for s in re.split(r"(?<=[।.!?])\s+|\n+", text) if s.strip()]
        if not lines and media:
            lines = o["labels"]
        if not lines:
            raise ValueError("Add a prompt, script, narration or media")
        seconds = float(o.get("seconds", 6))
        if gemini and o.get("story"):
            generated = cloud.gemini_plan(
                access or {},
                lines,
                o.get("bible") or "",
                job,
                o.get("style", ""),
                True,
                seconds,
            )
            lines = generated["story"]
        weights = [max(1, len(s.split())) for s in lines]
        starts = [
            round(seconds * 30 * sum(weights[:i]) / sum(weights))
            for i in range(len(lines))
        ]
    ends = starts[1:] + [round(seconds * 30)]
    if any(b <= a for a, b in zip(starts, ends)):
        raise ValueError("Overlapping timestamps or insufficient frames")
    if o["model"] == "Media" and o.get("match"):
        media = select_assets(lines, o["labels"], media)
    if o["model"] == "Media" and len(media) != len(lines):
        raise ValueError(
            f"Provide one ordered asset per scene ({len(lines)}). Scenes: "
            + " | ".join(lines)[:1200]
        )
    if o["model"] == "SD" and media:
        raise ValueError("Use Media or LTX for reference images")
    if o["model"] == "LTX" and len(media) not in (0, 1, len(lines)):
        raise ValueError("Supply one reference or one per scene")
    bible = o.get("bible") or ""
    context = " ".join(lines)
    if o.get("qwen"):
        bible = qwen(
            f"Give concise English continuity notes for named characters, clothes, places, time. Respect {bible}. Story: {context[:6000]}"
        )
    if gemini:
        generated = generated or cloud.gemini_plan(
            access or {}, lines, bible, job, o.get("style", "")
        )
        bible = generated["continuity"]
    scenes = []
    for i, line in enumerate(lines):
        check()
        visual = generated["shots"][i] if generated else line
        if o.get("qwen"):
            visual = qwen(
                f"Return only one short English film shot depicting exactly this spoken line: {line}. Resolve names from {bible}. Include action, emotion, setting, no text."
            )
        shot = [
            "wide establishing shot",
            "tracking shot",
            "emotional close-up",
            "slow dolly in",
        ][i % 4]
        prompt = f"{visual.rstrip('.,')}, {shot}, {o.get('style', 'photorealistic cinematic')}, natural light, {bible}".rstrip(
            ", "
        )
        if o["model"] == cloud.SOURCE:
            prompt = ". ".join(
                item.strip(" .")
                for item in [visual, o.get("style", "Cartoon animation"), bible]
                if item
            )
        scenes.append(
            dict(
                start_frame=starts[i],
                end_frame=ends[i],
                text=line,
                prompt=prompt,
                mood=theme(line),
                effect=environment(line),
                source=media[i % len(media)] if media else None,
            )
        )
    spoken = []
    for chunk in groups(words):
        spoken.append(
            dict(
                start=chunk[0]["start"],
                end=chunk[-1]["end"],
                text=" ".join(w["text"] for w in chunk),
            )
        )
    return dict(
        fps=30,
        planner_model=generated["model"]
        if generated
        else ("Ollama" if o.get("qwen") else "Offline"),
        speech_segments=spoken,
        seconds=seconds,
        continuity=bible,
        mood=theme(context),
        words=words,
        scenes=scenes,
    )


def subtitles(t, o, path):
    def stamp(s):
        cs = round(s * 100)
        return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"

    rows = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1280",
        "PlayResY: 720",
        "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
        "Style: Default,Nirmala UI,40,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,2,1,2,50,50,48,1",
        "[Events]",
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text",
    ]
    vertical = o.get("vertical")
    if vertical:
        rows[2:4] = ["PlayResX: 720", "PlayResY: 1280"]

    def add(a, b, txt, style=""):
        clean = re.sub(r"[{}\\\r\n]", " ", txt)
        rows.append(f"Dialogue: 0,{stamp(a)},{stamp(b)},Default,,0,0,0,,{style}{clean}")

    if o.get("subs", True):
        if t["words"]:
            for sentence in groups(t["words"]):
                for j in range(0, len(sentence), 6):
                    piece = sentence[j : j + 6]
                    add(
                        piece[0]["start"],
                        piece[-1]["end"],
                        " ".join(w["text"] for w in piece),
                    )
        else:
            for s in t["scenes"]:
                add(s["start_frame"] / 30, s["end_frame"] / 30, s["text"])
    d = t["seconds"]
    for a, b, key in [(0, min(2, d / 2), "opening"), (max(d / 2, d - 2), d, "closing")]:
        if o.get(key):
            add(a, b, o[key], r"{\an5\fs56\fad(200,200)}")
    if o["model"] != "Media" or o.get("reenact"):
        add(0, d, "AI REENACTMENT", r"{\an7\fs22}")
    if o.get("brand"):
        add(0, d, o["brand"], r"{\an9\fs22}")
    path.write_text("\n".join(rows) + "\n", encoding="utf8")
