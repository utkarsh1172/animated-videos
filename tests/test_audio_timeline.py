"""Exercise user-supplied speech placement with silent, nonmusical test files."""

import hashlib
import io
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import backend.main as api
from backend.database import StudioDatabase
from backend.media import export_timeline, probe, subtitles_srt


def silent_wav(path: Path, duration: float):
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes(b"\x00\x00" * round(16000 * duration))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and FFprobe required")
class AudioTimelineTests(unittest.TestCase):
    def test_audio_assignment_checks_length_and_marks_edits_stale(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = StudioDatabase(root / "db.sqlite3")
            clip = root / "voice.wav"
            silent_wav(clip, 2.0)
            with patch.object(api, "ROOT", root):
                with TestClient(api.create_app(db)) as client:
                    upload = client.post("/api/assets", data={"purpose": "dialogue"},
                                         files={"file": ("voice.wav", clip.read_bytes(), "audio/wav")})
                    self.assertEqual(upload.status_code, 200, upload.text)
                    asset = upload.json()
                    shot = db.project("monu_bird_pilot_v2")["shots"][0]
                    endpoint = f"/api/projects/monu_bird_pilot_v2/shots/{shot['id']}/audio-tracks"
                    too_long = client.post(endpoint, json={"asset_id": asset["id"], "role": "narration", "start_offset": 9})
                    self.assertEqual(too_long.status_code, 400)
                    saved = client.post(endpoint, json={"asset_id": asset["id"], "role": "narration", "start_offset": 2})
                    self.assertEqual(saved.status_code, 200, saved.text)
                    self.assertAlmostEqual(saved.json()[0]["duration"], 2.0, delta=0.01)
                    caption = client.get("/api/projects/monu_bird_pilot_v2/subtitles.srt").text
                    self.assertIn("00:00:02,000 --> 00:00:04,000", caption)
                    data = {key: value for key, value in shot.items() if key not in {"id", "ordinal", "revision", "selected_job_id"}}
                    data["narration"] += " बदलाव"
                    db.update_shot("monu_bird_pilot_v2", shot["id"], data)
                    self.assertTrue(db.shot_audio("monu_bird_pilot_v2")[0]["stale"])
                    track_id = db.shot_audio("monu_bird_pilot_v2")[0]["id"]
                    self.assertEqual(client.post(f"/api/projects/monu_bird_pilot_v2/audio-tracks/{track_id}/remove").json(), [])
                    self.assertTrue(Path(asset["path"]).is_file())

    def test_multiple_silent_recordings_mix_at_30fps_without_changing_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            clips = []
            for index, color in enumerate(("gray", "white")):
                path = root / f"clip{index}.mp4"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                                f"color=c={color}:s=320x180:r=30:d=1", "-an", "-c:v", "libx264",
                                "-pix_fmt", "yuv420p", str(path)], check=True)
                clips.append((path, 1))
            first, second = root / "first.wav", root / "second.wav"
            silent_wav(first, 0.5)
            silent_wav(second, 0.5)
            checksums = [hashlib.sha256(path.read_bytes()).hexdigest() for path in (first, second)]
            output = root / "result.mp4"
            result = export_timeline(clips, output, "16:9", shot_tracks=[(first, 0.0), (second, 1.25)], fps=30)
            self.assertEqual(result["fps"], "30/1")
            streams = probe(output)["streams"]
            self.assertTrue(any(stream["codec_type"] == "audio" and stream["codec_name"] == "aac" for stream in streams))
            self.assertEqual(checksums, [hashlib.sha256(path.read_bytes()).hexdigest() for path in (first, second)])

    def test_subtitle_bounds_use_actual_recording(self):
        shots = [{"id": "one", "duration": 10, "narration": "नमस्ते", "dialogue": ""}]
        tracks = [{"shot_id": "one", "role": "narration", "start_offset": 2.5, "duration": 3.25, "stale": False}]
        self.assertIn("00:00:02,500 --> 00:00:05,750", subtitles_srt(shots, tracks))


if __name__ == "__main__":
    unittest.main()
