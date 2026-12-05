import av
import subprocess
import time
from pathlib import Path
from studio import FF, validate
from planner import subtitles
import tempfile


def ff(args, check):
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(
            [FF, "-nostdin", "-v", "error", "-y", *map(str, args)], stderr=err
        )
        try:
            while p.poll() is None:
                check()
                time.sleep(0.15)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
        if p.returncode:
            err.seek(0)
            raise RuntimeError(err.read().decode(errors="replace")[-1200:])


def source_args(path):
    return ["-protocol_whitelist", "file,pipe", "-i", path]


def motion(src, n, size, i, tmp, check):
    w, h = size
    base = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    if src.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        z = [f"1+0.09*on/{n}", f"1.09-0.09*on/{n}", "1.1", "1.1"][i % 4]
        x = ["(iw-iw/zoom)/2"] * 2 + [
            f"(iw-iw/zoom)*on/{n}",
            f"(iw-iw/zoom)*(1-on/{n})",
        ]
        vf = f"{base},scale=iw*2:ih*2,zoompan=z='{z}':x='{x[i % 4]}':y='(ih-ih/zoom)/2':d={n}:s={w}x{h}:fps=30"
    else:
        with av.open(str(src)) as c:
            v = c.streams.video[0]
            d = float(
                v.duration * v.time_base if v.duration else c.duration / av.time_base
            )
        stretch = min(1.5, max(1, n / (30 * d)))
        vf = f"setpts=(PTS-STARTPTS)*{stretch},{base},fps=30,tpad=stop_mode=clone:stop_duration={n / 30 + 1}"
    ff(
        [
            *source_args(src),
            "-an",
            "-vf",
            vf + ",format=yuv420p",
            "-frames:v",
            n,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            tmp,
        ],
        check,
    )
    validate(tmp, n, size, False)


def transition(prev, current, n, size, tmp, check):
    # Blend the held final frame of the outgoing scene over the new shot.
    f = min(9, n // 3)
    graph = f"[0:v]trim=start_frame={prev[1] - 1},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop={f},fps=30[a];[1:v]fps=30[b];[a][b]xfade=transition=fade:duration={f / 30}:offset=0,format=yuv420p"
    ff(
        [
            *source_args(prev[0]),
            *source_args(current),
            "-filter_complex",
            graph,
            "-frames:v",
            n,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            tmp,
        ],
        check,
    )
    validate(tmp, n, size, False)


def asset(folder, tag):
    return next(
        (
            f
            for f in sorted(Path("assets", folder).iterdir())
            if f.stem.lower().startswith(tag.lower())
            and f.suffix.lower() in (".wav", ".mp3", ".flac", ".m4a", ".ogg")
        ),
        None,
    )


def dialogue_track(shots, dest, check):
    """Keep generated speech in sync with each trimmed shot, filling missing audio with silence."""
    import wave

    part = dest.with_suffix(".pcm")
    try:
        with wave.open(str(dest), "wb") as output:
            output.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
            for src, n in shots:
                check()
                with av.open(str(src)) as c:
                    has_audio = bool(c.streams.audio)
                data = b""
                if has_audio:
                    ff(
                        [
                            *source_args(src),
                            "-vn",
                            "-t",
                            n / 30,
                            "-ac",
                            2,
                            "-ar",
                            48000,
                            "-f",
                            "s16le",
                            part,
                        ],
                        check,
                    )
                    data = part.read_bytes()
                length = n * 1600 * 4
                output.writeframes(data[:length].ljust(length, b"\0"))
    finally:
        part.unlink(missing_ok=True)


def finish(t, o, clips, size, job, dest, check):
    manifest = job / "clips.txt"
    manifest.write_text("".join(f"file '{p.name}'\n" for p in clips), encoding="ascii")
    ass = job / "titles.ass"
    subtitles(t, o, ass)
    args = ["-f", "concat", "-safe", "1", "-i", manifest]
    filters = []
    tracks = []
    d = t["seconds"]
    fade = min(0.4, d / 4)
    af = f"afade=t=in:d={fade},afade=t=out:st={d - fade}:d={fade}"
    fmt = "aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS"
    voice = o.get("audio")
    music = o.get("music")
    if music == "Auto":
        music = asset("music", t["mood"])
    index = 1
    if voice:
        args += source_args(voice)
        split = ",asplit=2[voice][key]" if music else "[voice]"
        filters.append(
            f"[{index}:a]{fmt},loudnorm=I=-17:TP=-2:LRA=9,aresample=48000,apad,atrim=duration={d}"
            + split
        )
        index += 1
        tracks.append("[voice]")
    if music:
        args += ["-stream_loop", "-1", *source_args(music)]
        filters.append(f"[{index}:a]{fmt},atrim=duration={d},volume=0.15,{af}[bed]")
        index += 1
        if voice:
            filters.append(
                "[bed][key]sidechaincompress=threshold=0.018:ratio=8:attack=20:release=420[duck]"
            )
        tracks.append("[duck]" if voice else "[bed]")
    if o.get("effects", True):
        for s in t["scenes"]:
            fx = asset("sound_effects", s.get("effect") or s["mood"])
            if not fx:
                continue
            args += source_args(fx)
            offset = round(s["start_frame"] * 1000 / 30)
            length = (s["end_frame"] - s["start_frame"]) / 30
            filters.append(
                f"[{index}:a]{fmt},atrim=duration={length},volume=0.10,afade=t=out:st={max(0, length - 0.2)}:d=0.2,adelay={offset}:all=1[fx{index}]"
            )
            tracks.append(f"[fx{index}]")
            index += 1
    if not tracks:
        filters.append("anullsrc=r=48000:cl=stereo[silence]")
        tracks = ["[silence]"]
    filters.append(
        "".join(tracks)
        + f"amix=inputs={len(tracks)}:normalize=0,alimiter=limit=0.92:latency=1,apad,atrim=duration={d}[out]"
    )
    graph = job / "mix.txt"
    graph.write_text(";\n".join(filters), encoding="ascii")
    vf = f"fade=in:d={fade},fade=out:st={d - fade}:d={fade},ass={ass.as_posix()}:fontsdir=assets/fonts"
    ff(
        [
            *args,
            "-filter_complex_script",
            graph,
            "-map",
            "0:v",
            "-map",
            "[out]",
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            dest,
        ],
        check,
    )
    validate(dest, round(d * 30), size)
