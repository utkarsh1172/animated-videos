import unittest
import subprocess
import tempfile
import os
from pathlib import Path
from contextlib import chdir
from unittest.mock import patch
import cloud
from studio import ROOT, read, save, validate, FF
from pipeline import Control, prepare, run
import google_ui


class GoogleTests(unittest.TestCase):
    def test_free_story_and_prompts(self):
        import json

        result = {
            "story": ["A monkey runs.", "It jumps."],
            "shots": ["Monkey running", "Monkey jumping"],
            "continuity": "brown monkey",
        }
        catalog = {"free_text": [cloud.FREE_TEXT[0]], "auth": "Gemini API"}
        with (
            patch(
                "cloud.call", side_effect=[catalog, {"text": json.dumps(result)}]
            ) as sdk,
            patch("local.api") as ollama,
        ):
            job = prepare(
                dict(
                    text="Monkey adventure",
                    model="SD",
                    planner="Gemini",
                    story=True,
                    style="2D cartoon",
                    seconds=12,
                ),
                Control(),
                dict(auth={}, text_ok=True, budget=0),
            )
            timeline = read(Path("outputs/clips", job, "timeline.json"))
            self.assertEqual(timeline["planner_model"], cloud.FREE_TEXT[0])
            self.assertEqual(len(timeline["scenes"]), 2)
            self.assertIn("2D cartoon", timeline["scenes"][1]["prompt"])
            self.assertEqual(
                [a.args[1] for a in sdk.call_args_list], ["discover", "plan"]
            )
            ollama.assert_not_called()
            with cloud.ledger() as db:
                self.assertEqual(cloud.spent(db, job), 0)

    def test_free_guard(self):
        with patch("cloud.call") as sdk:
            with self.assertRaises(ValueError):
                cloud.gemini_plan({}, ["test"], "", self.job)
            sdk.assert_not_called()
            sdk.return_value = {
                "auth": "Gemini API",
                "free_text": [],
                "models": [cloud.OMNI],
                "billing": "Unknown",
            }
            self.assertFalse(cloud.available(sdk.return_value))
            with self.assertRaises(ValueError):
                cloud.gemini_plan({"text_ok": True}, ["test"], "", self.job)
            sdk.assert_called_once()
        with self.assertRaisesRegex(ValueError, "Free tier protection"):
            cloud.call({}, "submit", model=cloud.OMNI)

    def test_quota_does_not_retry(self):
        with patch(
            "cloud.call",
            side_effect=[
                {"auth": "Gemini API", "free_text": [cloud.TEXT]},
                ValueError("Quota"),
            ],
        ) as sdk:
            with self.assertRaisesRegex(ValueError, "Quota"):
                cloud.gemini_plan({"text_ok": True}, ["test"], "", self.job)
            self.assertEqual(sdk.call_count, 2)

    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / "temp"))
        self.enterContext(chdir(root))
        for p in (
            "cache",
            "outputs/clips",
            "outputs/final_videos",
            "outputs/shorts",
            "assets/fonts",
            "assets/sound_effects",
        ):
            Path(p).mkdir(parents=True)
        self.o = dict(
            model=cloud.SOURCE,
            video_model=cloud.OMNI,
            clip_seconds=4,
            seconds=4,
            text=cloud.MONKEY,
            subs=False,
        )
        self.job = prepare(self.o, Control())
        self.folder = Path("outputs/clips", self.job)
        self.t = read(self.folder / "timeline.json")
        self.o = read(self.folder / "settings.json")
        self.code, self.total, _ = cloud.quote(self.job, self.t, self.o)
        self.access = dict(auth={}, budget=0.30, approval="APPROVE " + self.code)
        self.s = self.t["scenes"][0]

    def test_credential_absence(self):
        with patch.dict(
            os.environ,
            {
                "GOOGLE_API_KEY": "",
                "GEMINI_API_KEY": "",
                "GOOGLE_APPLICATION_CREDENTIALS": "",
            },
        ):
            with self.assertRaisesRegex(ValueError, "No Google credential"):
                cloud.call({}, "discover")

    def test_sdk_contract(self):
        subprocess.run(
            [str(cloud.SDK), str(ROOT / "tests/sdk_contract.py")], check=True
        )

    def test_limits(self):
        self.assertEqual(self.total, 30)
        with patch("cloud.call") as sdk:
            for changes in (
                {"budget": 0.29},
                {"approval": ""},
                {"budget": float("nan")},
            ):
                with self.assertRaises(ValueError):
                    run(self.job, Control(), access={**self.access, **changes})
            self.s["prompt"] = "A changed shot"
            save(self.folder / "timeline.json", self.t)
            with self.assertRaises(ValueError):
                run(self.job, Control(), access=self.access)
            sdk.assert_not_called()

    def test_split(self):
        for n in (30, 60, 121):
            j = prepare({**self.o, "seconds": n}, Control())
            shots = read(Path("outputs/clips", j, "timeline.json"))["scenes"]
            self.assertEqual(
                sum(s["end_frame"] - s["start_frame"] for s in shots), 30 * n
            )
            self.assertTrue(all(3 <= s["seconds"] <= 4 for s in shots))
        with self.assertRaises(ValueError):
            prepare({**self.o, "video_model": cloud.VEO, "clip_seconds": 5}, Control())
        self.assertFalse(
            cloud.available(
                {"auth": "Gemini API", "billing": "Enabled", "models": [cloud.VEO]}
            )
        )

    def test_ambiguous_request(self):
        with patch("cloud.call", side_effect=TimeoutError) as sdk:
            with self.assertRaises(TimeoutError):
                cloud.obtain(self.job, self.s, self.o, self.access, lambda: None, print)
            with self.assertRaisesRegex(ValueError, "unknown"):
                cloud.obtain(self.job, self.s, self.o, self.access, lambda: None, print)
            self.assertEqual(sdk.call_count, 1)

    def test_resume_poll_and_failure(self):
        key = cloud.identity(self.s, self.o)
        cloud.reserve(key, self.job, 30, 0.30)
        cloud.mark(key, "pending", "operation-1")
        with patch("cloud.call", return_value={"state": "failed"}) as sdk:
            with self.assertRaisesRegex(ValueError, "terminal"):
                cloud.obtain(self.job, self.s, self.o, self.access, lambda: None, print)
            self.assertEqual(sdk.call_args.args[1], "poll")
        with self.assertRaises(ValueError):
            cloud.reserve("new", self.job, 30, 0.30)
        self.assertEqual(cloud.state(key)[0], "failed")
        self.assertIn("0.60", google_ui.review(self.job, 1, True)[0])

    def test_cached_dialogue_export(self):
        # This is previously rendered local footage, never a Google generation.
        fixture = ROOT / "outputs/final_videos/a3447a61f1bd7f1cef287274.mp4"
        if not fixture.exists():
            self.skipTest("Local narrated fixture unavailable")
        key = cloud.identity(self.s, self.o)
        dest = Path("cache", key + ".mp4")
        subprocess.run(
            [
                FF,
                "-v",
                "error",
                "-i",
                str(fixture),
                "-t",
                "4",
                "-vf",
                "scale=384:216",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                str(dest),
            ],
            check=True,
        )
        cloud.validate_movie(dest, 4, False)
        cloud.reserve(key, self.job, 30, 0.30)
        cloud.mark(key, "complete", "cached")
        self.access["approval"] = "APPROVE " + cloud.quote(self.job, self.t, self.o)[0]
        with patch("cloud.require"), patch("cloud.call") as sdk:
            dest = run(self.job, Control(), lambda *args: None, self.access)
            sdk.assert_not_called()
            validate(dest, 120, [384, 216])
            with cloud.av.open(dest) as c:
                self.assertGreater(
                    max(abs(f.to_ndarray()).max() for f in c.decode(audio=0)), 0.01
                )
