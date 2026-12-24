import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import backend.main as api
from backend.database import StudioDatabase
from backend.kokoro_worker import segments
from backend.local_voice import capabilities

PROJECT = Path(__file__).resolve().parent.parent


class VoiceTests(unittest.TestCase):
    def test_no_model_is_downloaded_or_offered_when_not_installed(self):
        with tempfile.TemporaryDirectory() as folder:
            status = capabilities(Path(folder))
            self.assertFalse(status["installed"])
            self.assertEqual(status["voices"], [])

    def test_long_text_segments_do_not_drop_words(self):
        text = "नन्ही चिड़िया की कहानी। " * 25
        pieces = segments(text, limit=80)
        self.assertTrue(all(len(piece) <= 80 for piece in pieces))
        self.assertEqual(" ".join(pieces).split(), text.split())


@unittest.skipUnless(os.environ.get("MONU_REAL_VOICE_TEST") == "1", "Opt-in local Hindi voice test")
class RealVoiceTest(unittest.TestCase):
    def test_generate_and_assign_hindi_narration_offline_in_temporary_project(self):
        with tempfile.TemporaryDirectory(prefix="monu-neutral-voice-") as folder:
            root = Path(folder)
            tools = root / ".tools"
            tools.mkdir()
            (tools / "kokoro").symlink_to(PROJECT / ".tools/kokoro", target_is_directory=True)
            (tools / "voice-venv").symlink_to(PROJECT / ".tools/voice-venv", target_is_directory=True)
            db = StudioDatabase(root / "data/studio.sqlite3")
            shot = db.project("monu_bird_pilot_v2")["shots"][0]
            with patch.object(api, "ROOT", root):
                with TestClient(api.create_app(db)) as client:
                    self.assertTrue(client.get("/api/local-voice/capabilities").json()["installed"])
                    response = client.post(f"/api/projects/monu_bird_pilot_v2/shots/{shot['id']}/local-voice",
                                           json={"role": "narration", "voice": "hf_alpha", "speed": 1})
                    self.assertEqual(response.status_code, 200, response.text)
                    result = response.json()
                    self.assertTrue(result["attached"], result.get("warning"))
                    self.assertGreater(result["asset"]["metadata"]["duration_seconds"], 1)
                    self.assertLessEqual(result["asset"]["metadata"]["duration_seconds"], shot["duration"])
                    self.assertEqual(result["tracks"][0]["role"], "narration")
                    self.assertFalse(result["tracks"][0]["stale"])


if __name__ == "__main__":
    unittest.main()
