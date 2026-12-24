"""Optional real Godot queue test using only temporary neutral geometric artwork."""

import os
import copy
import shutil
import io
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageChops, ImageDraw

import backend.main as api
from backend.database import StudioDatabase
from backend.media import inspect_asset, probe
from rig_fixture import neutral_rig_zip

PROJECT = Path(__file__).resolve().parent.parent
GODOT = PROJECT / ".tools/godot-4.8/Godot.app/Contents/MacOS/Godot"


@unittest.skipUnless(os.environ.get("MONU_REAL_GODOT_TEST") == "1" and GODOT.is_file(), "Opt-in real local Godot test")
class RealGodotQueueTest(unittest.TestCase):
    def test_queue_renders_a_silent_neutral_windmill_diagnostic(self):
        with tempfile.TemporaryDirectory(prefix="monu-neutral-integration-") as folder:
            root = Path(folder)
            upload = root / "uploads"
            upload.mkdir()
            db = StudioDatabase(root / "data/studio.sqlite3")
            reference = upload / "neutral_reference.png"
            background = upload / "neutral_background.png"
            Image.new("RGB", (256, 256), (150, 150, 150)).save(reference)
            Image.new("RGB", (640, 360), (230, 230, 230)).save(background)
            ref = db.add_asset("neutral reference", "image", "character", reference)
            db.set_character_reference("monu_v1", ref["id"])
            db.approve_character("monu_v1", ref["sha256"])
            environment = db.add_asset("neutral backdrop", "image", "environment", background)
            db.approve_asset(environment["id"], environment["sha256"])
            leaves_path = upload / "neutral_leaves.png"
            leaves = Image.new("RGBA", (640, 360))
            ImageDraw.Draw(leaves).rectangle((30, 30, 100, 80), fill=(110, 110, 110, 255))
            leaves.save(leaves_path)
            leaves_asset = db.add_asset("neutral leaves", "image", "environment", leaves_path)
            db.approve_asset(leaves_asset["id"], leaves_asset["sha256"])
            sprite_ids = []
            for index in range(3):
                path = upload / f"neutral_sprite_{index}.png"
                sprite = Image.new("RGBA", (256, 256))
                ImageDraw.Draw(sprite).rectangle((60 + index * 25, 95, 150 + index * 20, 145), fill=(80 + index * 30, 80, 80, 255))
                sprite.save(path)
                asset = db.add_asset(f"neutral sprite {index}", "image", "sprite", path)
                db.approve_asset(asset["id"], asset["sha256"])
                sprite_ids.append(asset["id"])
            rig_path = root / "neutral.zip"
            neutral_rig_zip(rig_path)
            shot = db.project("storybook_test")["shots"][0]
            plan = {"shot_id": shot["id"], "duration_seconds": 10, "environment_id": "environment_pending",
                    "characters": [{"character_id": "monu_v1", "position": {"x": 0.35, "y": 0.8}, "facing": "right",
                                    "actions": [{"animation": "walk", "start": 0, "end": 8, "travel_x": 0.18},
                                                {"animation": "idle", "start": 8, "end": 10, "travel_x": 0}],
                                    "emotions": [{"time": 0, "expression": "happy"}, {"time": 8, "expression": "curious"}]}],
                    "camera": {"movement": "side_tracking", "easing": "smooth"}, "lighting": "AFTERNOON",
                    "narration": "", "dialogue": "", "object_interactions": [
                        {"start": 0, "end": 10, "prop": "windmill", "action": "hold", "character_id": "monu_v1"}],
                    "environmental_motion": ["leaves"], "actors": [
                        {"actor_id": "sparrow", "body_asset_id": sprite_ids[0], "left_wing_asset_id": sprite_ids[1],
                         "right_wing_asset_id": sprite_ids[2], "position": {"x": 0.7, "y": 0.7},
                         "left_wing_pivot": {"x": 0.35, "y": 0.5}, "right_wing_pivot": {"x": 0.65, "y": 0.5},
                         "size": 0.12, "facing": "right", "actions": [
                             {"animation": "drink", "start": 0, "end": 3},
                             {"animation": "fly", "start": 3, "end": 10, "destination": {"x": 0.9, "y": 0.2}}]}],
                    "transition": "cut"}
            db.save_animation_plan("storybook_test", shot["id"], shot["revision"], plan)
            with patch.object(api, "ROOT", root):
                app = api.create_app(db)
                app.state.local_manager.godot_path = str(GODOT)
                app.state.local_manager.diagnostic_path = root / "neutral_feet.csv"
                with TestClient(app) as client:
                    response = client.post("/api/characters/monu_v1/rigs",
                                           files={"file": ("neutral.zip", rig_path.read_bytes(), "application/zip")})
                    self.assertEqual(response.status_code, 200, response.text)
                    rig = response.json()
                    self.assertEqual(client.post(f"/api/rigs/{rig['id']}/approve", json={"sha256": rig["sha256"]}).status_code, 200)
                    payload = {"rig_id": rig["id"], "environment_asset_id": environment["id"], "quality": "preview"}
                    base = f"/api/projects/storybook_test/shots/{shot['id']}/local-render"
                    self.assertEqual(client.post(base + "/check", json=payload).status_code, 400)
                    payload["environment_layers"] = {"leaves": leaves_asset["id"]}
                    pilot = db.project("monu_bird_pilot_v2")["shots"][0]
                    pilot_plan = copy.deepcopy(plan)
                    pilot_plan["shot_id"] = pilot["id"]
                    pilot_plan["narration"] = pilot["narration"]
                    db.save_animation_plan("monu_bird_pilot_v2", pilot["id"], pilot["revision"], pilot_plan)
                    pilot_check = f"/api/projects/monu_bird_pilot_v2/shots/{pilot['id']}/local-render/check"
                    blocked = client.post(pilot_check, json=payload)
                    self.assertEqual(blocked.status_code, 400)
                    self.assertIn("10-second windmill test", blocked.json()["detail"])
                    checked = client.post(base + "/check", json=payload)
                    self.assertEqual(checked.status_code, 200, checked.text)
                    queued = client.post(base, json=payload)
                    self.assertEqual(queued.status_code, 200, queued.text)
                    job_id = queued.json()["id"]
                    deadline = time.monotonic() + 90
                    while time.monotonic() < deadline:
                        job = db.job(job_id)
                        if job["state"] in {"completed", "failed", "cancelled"}:
                            break
                        time.sleep(0.25)
                    self.assertEqual(job["state"], "completed", job.get("error"))
                    info = probe(Path(job["output_path"]))
                    video = next(s for s in info["streams"] if s["codec_type"] == "video")
                    self.assertEqual((video["width"], video["height"]), (640, 360))
                    self.assertEqual(video["codec_name"], "h264")
                    self.assertFalse(any(s["codec_type"] == "audio" for s in info["streams"]))
                    frames = []
                    for second in (1, 6):
                        result = subprocess.run(
                            ["ffmpeg", "-nostdin", "-v", "error", "-ss", str(second), "-i", job["output_path"],
                             "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                            check=True, capture_output=True, timeout=20)
                        frames.append(Image.open(io.BytesIO(result.stdout)).convert("RGB"))
                    self.assertIsNotNone(ImageChops.difference(frames[0], frames[1]).getbbox(), "Diagnostic frames did not move")
                    measurements = [[float(value) for value in line.split(",")]
                                    for line in (root / "neutral_feet.csv").read_text().splitlines()]
                    stance = [row for row in measurements if 0.18 <= row[0] <= 0.34]
                    self.assertGreaterEqual(len(stance), 3)
                    self.assertLess(max(row[1] for row in stance) - min(row[1] for row in stance), 3.0,
                                    "The test stance foot slid too far horizontally")
                    if os.environ.get("MONU_GODOT_SNAPSHOT"):
                        frames[0].save(os.environ["MONU_GODOT_SNAPSHOT"])
                    self.assertEqual(db.project("storybook_test")["shots"][0]["selected_job_id"], job_id)
                    self.assertEqual(client.post(pilot_check, json=payload).status_code, 400)
                    db.review_job(job_id, True, True)
                    self.assertEqual(client.post(pilot_check, json=payload).status_code, 200)
                    sample = PROJECT / "outputs/voice-tests/kokoro-alpha-sample.wav"
                    if sample.is_file():
                        # Use the owner's explicitly approved local voice sample in an isolated diagnostic project.
                        recorded = upload / "local_diagnostic_speech.wav"
                        shutil.copyfile(sample, recorded)
                        recorded_asset = db.add_asset("local voice test", "audio", "dialogue", recorded)
                        data = {key: value for key, value in pilot.items() if key not in {"id", "ordinal", "revision", "selected_job_id"}}
                        data["dialogue"] = "एक सुबह मोनू को रास्ते में एक प्यासी नन्ही चिड़िया दिखी।"
                        pilot = db.update_shot("monu_bird_pilot_v2", pilot["id"], data)["shots"][0]
                        pilot_plan["dialogue"] = data["dialogue"]
                        db.save_animation_plan("monu_bird_pilot_v2", pilot["id"], pilot["revision"], pilot_plan)
                        db.set_shot_audio("monu_bird_pilot_v2", pilot["id"], recorded_asset["id"], "dialogue", 0,
                                          inspect_asset(recorded, "dialogue")["duration_seconds"])
                        second = client.post(pilot_check.removesuffix("/check"), json=payload)
                        self.assertEqual(second.status_code, 200, second.text)
                        second_id = second.json()["id"]
                        deadline = time.monotonic() + 90
                        while time.monotonic() < deadline:
                            talking = db.job(second_id)
                            if talking["state"] in {"completed", "failed", "cancelled"}:
                                break
                            time.sleep(0.25)
                        self.assertEqual(talking["state"], "completed", talking.get("error"))
                        mouth = [line.split(",")[-1] for line in (root / "neutral_feet.csv").read_text().splitlines()]
                        self.assertIn("1", mouth, "The speaking mouth never opened")
                        self.assertIn("0", mouth, "The speaking mouth never closed")
                    print("Neutral local queue diagnostic:", job["usage"])


if __name__ == "__main__":
    unittest.main()
