"""Exercise the full job path with a fake provider and temporary assets only."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

import backend.jobs as jobs
import backend.main as api
from backend.database import StudioDatabase
from backend.media import subtitles_srt


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and FFprobe required")
class MockProductionFlowTests(unittest.TestCase):
    def test_approved_reference_to_mock_clip_and_export(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            upload = root / "uploads"
            upload.mkdir()
            for name in ("character.png", "environment.png"):
                Image.new("RGB", (256, 256), "#b98b59").save(upload / name)
            sample = root / "synthetic-silent.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                            "testsrc2=s=320x180:r=24:d=10", "-an", "-c:v", "libx264",
                            "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(sample)], check=True)

            class FakeProvider:
                def submit(self, payload):
                    self.assert_silent = payload["generate_audio"] is False
                    if not self.assert_silent:
                        raise AssertionError("Mock must request silent video")
                    return "fake-task-123"

                def status(self, task_id):
                    return {"status": "succeeded", "content": {"url": "https://example.invalid/silent.mp4"},
                            "usage": {"output_seconds": 10}}

                def download(self, url, destination):
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(sample, destination)
                    return destination

            class ImmediateThread:
                def __init__(self, target, args=(), daemon=None):
                    self.target, self.args = target, args

                def start(self):
                    self.target(*self.args)

            db = StudioDatabase(root / "db.sqlite3")
            character = db.add_asset("character", "image", "character", upload / "character.png")
            environment = db.add_asset("environment", "image", "environment", upload / "environment.png")
            db.set_character_reference("monu_v1", character["id"])
            db.approve_character("monu_v1", character["sha256"])
            db.approve_asset(environment["id"], environment["sha256"])
            with patch.object(api, "ROOT", root), patch.object(jobs, "ROOT", root), \
                 patch.object(jobs, "MiniMaxH3Provider", FakeProvider), \
                 patch.object(jobs.threading, "Thread", ImmediateThread), \
                 patch.dict(os.environ, {"MINIMAX_API_KEY": "fake-test-key"}):
                client = TestClient(api.create_app(db))
                self.assertEqual(client.put("/api/settings", json={"max_generation_usd": 2}).status_code, 200)
                base = "/api/projects/storybook_test/shots/storybook_test_1"
                config = {"environment_asset_id": environment["id"], "model": "MiniMax-H3", "resolution": "768P"}
                dry = client.post(base + "/dry-run", json=config)
                self.assertEqual(dry.status_code, 200, dry.text)
                self.assertEqual(dry.json()["warnings"], [])
                submitted = client.post(base + "/generate", json={**config, "confirmation": dry.json()["confirmation"]})
                self.assertEqual(submitted.status_code, 200, submitted.text)
                job = db.job(submitted.json()["id"])
                self.assertEqual(job["state"], "completed")
                self.assertEqual(job["remote_task_id"], "fake-task-123")
                self.assertEqual(db.project("storybook_test")["shots"][0]["selected_job_id"], job["id"])
                blocked = client.post("/api/projects/storybook_test/export", json={"ratio": "16:9"})
                self.assertEqual(blocked.status_code, 400, blocked.text)
                incomplete_review = client.post(f"/api/jobs/{job['id']}/review", json={"identity_checked": True, "motion_checked": False})
                self.assertEqual(incomplete_review.status_code, 400, incomplete_review.text)
                reviewed = client.post(f"/api/jobs/{job['id']}/review", json={"identity_checked": True, "motion_checked": True})
                self.assertEqual(reviewed.status_code, 200, reviewed.text)
                self.assertTrue(reviewed.json()["reviewed_sha256"])
                export = client.post("/api/projects/storybook_test/export", json={"ratio": "16:9"})
                self.assertEqual(export.status_code, 200, export.text)
                self.assertEqual(export.json()["fps"], "24/1")
                self.assertTrue(Path(export.json()["path"]).is_file())
                with Path(job["output_path"]).open("ab") as clip:
                    clip.write(b"changed after review")
                self.assertEqual(client.post("/api/projects/storybook_test/export", json={"ratio": "16:9"}).status_code, 400)
                client.close()

    def test_subtitle_export_preserves_dialogue_and_shot_time(self):
        text = subtitles_srt([{"duration": 10, "dialogue": ""}, {"duration": 5, "dialogue": "अरे! इसके अंदर क्या है?"}])
        self.assertIn("00:00:10,000 --> 00:00:15,000", text)
        self.assertIn("अरे! इसके अंदर क्या है?", text)

    def test_import_local_clip_without_paid_provider(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            upload = root / "uploads"
            upload.mkdir()
            for name in ("character.png", "environment.png"):
                Image.new("RGB", (256, 256), "#b98b59").save(upload / name)
            sample = root / "synthetic-silent.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                            "testsrc2=s=320x180:r=24:d=10", "-an", "-c:v", "libx264",
                            "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(sample)], check=True)
            db = StudioDatabase(root / "db.sqlite3")
            char = db.add_asset("character", "image", "character", upload / "character.png")
            env = db.add_asset("environment", "image", "environment", upload / "environment.png")
            db.set_character_reference("monu_v1", char["id"])
            shot = db.project("storybook_test")["shots"][0]
            endpoint = "/api/projects/storybook_test/shots/storybook_test_1/import-local-video"
            form = {"environment_asset_id": env["id"], "source_revision": shot["revision"]}
            def upload_clip(client, fields):
                return client.post(endpoint, data=fields, files={"file": ("local.mp4", sample.read_bytes(), "video/mp4")})
            with patch.object(api, "ROOT", root), patch.object(jobs, "MiniMaxH3Provider", side_effect=AssertionError("No paid provider")):
                client = TestClient(api.create_app(db))
                self.assertEqual(upload_clip(client, form).status_code, 400)
                db.approve_character("monu_v1", char["sha256"])
                db.approve_asset(env["id"], env["sha256"])
                plan = client.get("/api/projects/storybook_test/shots/storybook_test_1/local-plan")
                self.assertEqual(plan.status_code, 200, plan.text)
                self.assertIn("monu_storybook_v1", plan.json()["prompt"])
                self.assertFalse(plan.json()["engine_connected"])
                self.assertEqual(upload_clip(client, {**form, "source_revision": "stale"}).status_code, 400)
                imported = upload_clip(client, form)
                self.assertEqual(imported.status_code, 200, imported.text)
                job = imported.json()
                self.assertEqual(job["request"]["provider"], "local_import")
                self.assertEqual(job["estimated_cents"], 0)
                self.assertEqual(db.project("storybook_test")["shots"][0]["selected_job_id"], job["id"])
                self.assertEqual(client.get(f"/api/jobs/{job['id']}/video").status_code, 200)
                self.assertEqual(client.post("/api/projects/storybook_test/export", json={"ratio": "16:9"}).status_code, 400)
                self.assertEqual(client.post(f"/api/jobs/{job['id']}/review", json={"identity_checked": True, "motion_checked": True}).status_code, 200)
                export = client.post("/api/projects/storybook_test/export", json={"ratio": "16:9"})
                self.assertEqual(export.status_code, 200, export.text)
                client.close()


if __name__ == "__main__":
    unittest.main()
