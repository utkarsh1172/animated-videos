import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from backend.media import export_timeline, probe


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and FFprobe required")
class ExportTests(unittest.TestCase):
    def test_silent_shots_export_at_24fps(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            clips = []
            for index, color in enumerate(("red", "blue")):
                path = root / f"clip{index}.mp4"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                                f"color=c={color}:s=320x180:r=24:d=1", "-an", "-c:v", "libx264",
                                "-pix_fmt", "yuv420p", str(path)], check=True)
                clips.append((path, 1))
            output = root / "export.mp4"
            result = export_timeline(clips, output, "16:9")
            self.assertEqual((result["width"], result["height"]), (1920, 1080))
            self.assertAlmostEqual(result["duration_seconds"], 2, delta=0.1)
            streams = probe(output)["streams"]
            video = next(s for s in streams if s["codec_type"] == "video")
            self.assertEqual(video["avg_frame_rate"], "24/1")
            self.assertEqual(video["codec_name"], "h264")
            self.assertFalse(any(s["codec_type"] == "audio" for s in streams))


if __name__ == "__main__":
    unittest.main()
