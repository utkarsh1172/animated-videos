import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

import backend.main as studio_api
from backend.database import StudioDatabase


class StudioApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        manifest_dir = self.root / "assets/characters/monu_v1"
        manifest_dir.mkdir(parents=True)
        shutil.copyfile(Path(__file__).resolve().parent.parent / "assets/characters/monu_v1/character.json", manifest_dir / "character.json")
        self.db = StudioDatabase(self.root / "studio.sqlite3")
        self.root_patch = patch.object(studio_api, "ROOT", self.root)
        self.root_patch.start()
        self.client = TestClient(studio_api.create_app(self.db))

    def tearDown(self):
        self.client.close()
        self.root_patch.stop()
        self.temp.cleanup()

    def test_dry_run_shows_missing_approval_without_provider_call(self):
        with patch("backend.h3.MiniMaxH3Provider.submit", side_effect=AssertionError("should not submit")):
            response = self.client.post("/api/projects/storybook_test/shots/storybook_test_1/dry-run", json={})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertFalse(result["submitted"])
        self.assertEqual(result["estimated_usd"], "0.80")
        self.assertIn("Approve the character", result["warnings"][0])
        self.assertIn("monu_storybook_v1", result["request"]["prompt"])

    def test_character_reference_upload_and_explicit_approval(self):
        buffer = io.BytesIO()
        Image.new("RGB", (256, 256), "#b98b59").save(buffer, format="PNG")
        image = buffer.getvalue()
        result = self.client.post("/api/assets", data={"purpose": "character"},
                                  files={"file": ("draft.png", image, "image/png")})
        self.assertEqual(result.status_code, 200, result.text)
        asset = result.json()
        self.assertEqual(asset["approved"], 0)
        self.assertEqual(self.client.post("/api/characters/monu_v1/reference", json={"asset_id": asset["id"]}).status_code, 200)
        self.assertIsNone(self.db.character("monu_v1")["approved_sha256"])
        approved = self.client.post("/api/characters/monu_v1/approve", json={"sha256": asset["sha256"]})
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertEqual(approved.json()["approved_sha256"], asset["sha256"])
        manifest = (self.root / "assets/characters/monu_v1/character.json").read_text()
        self.assertIn(asset["sha256"], manifest)

    def test_manifest_write_failure_clears_character_approval(self):
        buffer = io.BytesIO()
        Image.new("RGB", (256, 256), "#b98b59").save(buffer, format="PNG")
        asset = self.client.post("/api/assets", data={"purpose": "character"},
                                 files={"file": ("draft.png", buffer.getvalue(), "image/png")}).json()
        self.client.post("/api/characters/monu_v1/reference", json={"asset_id": asset["id"]})
        with patch.object(studio_api, "sync_monu_manifest", side_effect=OSError("disk error")):
            result = self.client.post("/api/characters/monu_v1/approve", json={"sha256": asset["sha256"]})
        self.assertEqual(result.status_code, 400)
        self.assertIsNone(self.db.character("monu_v1")["approved_sha256"])

    def test_external_browser_origin_is_rejected(self):
        response = self.client.post("/api/projects", headers={"Origin": "https://example.com"},
                                    json={"title": "x", "idea": "y"})
        self.assertEqual(response.status_code, 403)

    def test_local_story_keeps_requested_duration(self):
        result = self.client.post("/api/projects", json={"title": "Episode", "idea": "A paper windmill", "duration": 480})
        self.assertEqual(result.status_code, 200, result.text)
        shots = result.json()["shots"]
        self.assertEqual(len(shots), 48)
        self.assertEqual(sum(shot["duration"] for shot in shots), 480)

    def test_project_can_use_30_fps(self):
        result = self.client.post("/api/projects", json={"title": "Test", "idea": "A walk", "fps": 30})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["fps"], 30)


if __name__ == "__main__":
    unittest.main()
