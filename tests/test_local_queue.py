import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from backend.database import StudioDatabase, now
from backend.local_renderer import LocalAnimationManager


class LocalQueueTests(unittest.TestCase):
    def test_watchdog_stops_when_studio_pipe_closes(self):
        script = Path(__file__).resolve().parent.parent / "backend/render_watchdog.py"
        process = subprocess.Popen([sys.executable, str(script), "/bin/sleep", "30"],
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.3)
        process.stdin.close()
        self.assertNotEqual(process.wait(timeout=6), 0)

    def test_running_process_can_pause_resume_and_cancel(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = StudioDatabase(root / "data/db.sqlite3")
            job_id = "neutral_queue_test"
            with db.connect() as connection:
                connection.execute("INSERT INTO jobs VALUES (?,?,?,?,?,'processing',NULL,0,NULL,NULL,NULL,?,?)",
                                   (job_id, "storybook_test", "storybook_test_1", job_id,
                                    json.dumps({"provider": "local_godot"}), now(), now()))
            manager = LocalAnimationManager(db, root)
            errors = []
            def run():
                try:
                    manager._run(["/bin/sleep", "30"], job_id)
                except ValueError as exc:
                    errors.append(str(exc))
            worker = threading.Thread(target=run)
            worker.start()
            deadline = time.monotonic() + 5
            while manager._process is None and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertIsNotNone(manager._process)
            manager.pause(job_id)
            deadline = time.monotonic() + 5
            while db.job(job_id)["state"] != "paused" and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(db.job(job_id)["state"], "paused")
            manager.resume(job_id)
            self.assertEqual(db.job(job_id)["state"], "processing")
            manager.cancel(job_id)
            worker.join(timeout=6)
            self.assertFalse(worker.is_alive())
            self.assertTrue(any("cancelled" in message for message in errors))


if __name__ == "__main__":
    unittest.main()
