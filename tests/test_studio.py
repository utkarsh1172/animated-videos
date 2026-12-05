import unittest
import socket
import threading
import subprocess
import os
import time
from pathlib import Path
import av
from studio import CFG, hardware, duration, validate, read, ROOT, FF
from pipeline import prepare, run, Control
from local import transcribe, graph
from planner import groups, theme, select_assets


class Studio(unittest.TestCase):
    def test_clip_selection(self):
        self.assertEqual(
            select_assets(["मुंबई में।", "train arrives"], ["train", "मुंबई"], ["a", "b"]),
            ["b", "a"],
        )
        with self.assertRaises(ValueError):
            select_assets(["night"], ["rain"], ["a"])
        with self.assertRaises(ValueError):
            select_assets(["rain"], ["rain one", "rain two"], ["a", "b"])

    def test_hardware_config(self):
        self.assertIn("RAM", hardware())
        self.assertEqual(CFG["profiles"]["FullHD"], [1920, 1080])
        self.assertEqual(CFG["fps"], 30)

    def test_offline(self):
        with self.assertRaises(PermissionError):
            socket.getaddrinfo("example.invalid", 443)
        with socket.socket() as s, self.assertRaises(PermissionError):
            s.connect(("192.0.2.1", 80))

    def test_semantic(self):
        w = [
            dict(text=a, start=b, end=b + 0.2)
            for a, b in [
                ("मुंबई", 0),
                ("में।", 0.5),
                ("अचानक", 0.8),
                ("बारिश", 1.3),
                ("रात", 3.2),
            ]
        ]
        self.assertEqual([len(i) for i in groups(w)], [2, 2, 1])
        self.assertEqual(theme("पुलिस"), "investigation")

    def test_reject_bad_input(self):
        with self.assertRaises(ValueError):
            prepare({}, Control())
        with self.assertRaises(ValueError):
            run("../", Control())
        with self.assertRaises(FileNotFoundError):
            prepare({"media": ["absent-video.mp4"]}, Control())

    def test_pause_cancel(self):
        c = Control()
        c.state = "pause"
        worker = threading.Thread(target=c.check)
        worker.start()
        time.sleep(0.1)
        self.assertTrue(worker.is_alive())
        c.state = "run"
        worker.join(2)
        self.assertFalse(worker.is_alive())
        c.state = "cancel"
        with self.assertRaises(InterruptedError):
            c.check()

    @unittest.skipUnless(
        Path("models/base/model.bin").exists(), "Speech model not installed"
    )
    def test_speech_mix_resume(self):
        import tempfile
        from contextlib import chdir

        sandbox = self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / "temp"))
        self.enterContext(chdir(sandbox))
        for folder in (
            "cache",
            "outputs/clips",
            "outputs/shorts",
            "outputs/final_videos",
            "assets/fonts",
            "assets/sound_effects",
        ):
            Path(folder).mkdir(parents=True)
        sample = ROOT / "temp/test-speech.wav"
        command = """Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SetOutputToWaveFile($env:TEST_WAV)
$s.Speak('A train arrives at the station. Then the sun rises over the city.')
$s.Dispose()"""
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            env=dict(os.environ, TEST_WAV=str(sample)),
            check=True,
        )
        words = transcribe(sample, "en")
        self.assertIn("train", " ".join(w["text"] for w in words).lower())
        parts = list(groups(words))
        self.assertGreaterEqual(len(parts), 2)
        photos = list(Path(os.environ["WINDIR"], "Web/Wallpaper").rglob("*.jpg"))
        if len(photos) < len(parts):
            self.skipTest("Requires Windows wallpaper fixtures")
        c = Control()
        o = dict(
            audio=str(sample),
            language="en",
            media=list(map(str, photos[: len(parts)])),
            vertical=True,
            music=str(Path(os.environ["WINDIR"], "Media/Alarm01.wav")),
            opening="मुंबई",
            closing="End",
        )
        j = prepare(o, c)
        t = read(Path("outputs/clips", j, "timeline.json"))
        self.assertEqual(
            t["scenes"][1]["start_frame"], round(parts[1][0]["start"] * 30)
        )
        cache = []

        def checkpoint(x, msg, clip):
            if clip:
                cache.append(Path(clip))
                c.state = "cancel"

        with self.assertRaises(InterruptedError):
            run(j, c, checkpoint)
        before = cache[0].stat().st_mtime_ns
        dest = run(j, Control(), lambda *args: None)
        self.assertEqual(cache[0].stat().st_mtime_ns, before)
        validate(dest, round(duration(sample) * 30), [216, 384])
        with av.open(dest) as m:
            self.assertGreater(
                max(abs(f.to_ndarray()).max() for f in m.decode(audio=0)), 0.01
            )
        subprocess.run(
            [FF, "-v", "error", "-xerror", "-i", dest, "-f", "null", "-"], check=True
        )
        clips = [str(p.resolve()) for p in Path("outputs/clips", j).glob("*.mp4")][:2]
        j2 = prepare(
            dict(text="One. Two.", seconds=3, media=clips, transition="Cut"), Control()
        )
        validate(run(j2, Control(), lambda *a: None), 90, [384, 216])

    @unittest.skipUnless(
        os.getenv("STUDIO_AI_TEST") == "1", "Opt in after SD installation"
    )
    def test_real_offline_sd(self):
        from local import api

        self.assertTrue(api("8188/system_stats")["devices"])
        from unittest.mock import patch

        self.enterContext(patch.dict(CFG, sd_steps=5, sd_width=320, sd_height=192))
        g = graph("Mumbai", "SD", None, False, 42)
        self.assertEqual(g["9"]["inputs"]["steps"], 5)
        c = Control()
        j = prepare(
            dict(
                text="A yellow and black taxi on a rain soaked Mumbai street, golden headlights, blue hour, 35mm film photograph",
                model="SD",
                seconds=3,
                subs=False,
            ),
            c,
        )
        path = run(j, c)
        validate(path, 90, [384, 216])
        with av.open(path) as m:
            frames = list(m.decode(video=0))
            self.assertEqual(len(frames), 90)
            a, b = [
                frames[k].to_ndarray(format="rgb24").astype(float) for k in (20, 70)
            ]
            self.assertGreater(a.std(), 10)
            self.assertGreater(abs(a - b).mean(), 0.5)
        print("Validated motion export", path)


if __name__ == "__main__":
    unittest.main()
