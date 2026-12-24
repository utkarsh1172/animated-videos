import tempfile
import unittest
from pathlib import Path

from backend.database import StudioDatabase, confirmation_text


class StudioDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = StudioDatabase(self.root / "studio.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def _asset(self, name, purpose):
        path = self.root / name
        path.write_bytes(name.encode())
        return self.db.add_asset(name, "image", purpose, path)

    def test_character_and_environment_require_explicit_approval(self):
        self.assertIsNone(self.db.character("monu_v1")["approved_sha256"])
        char = self._asset("character.png", "character")
        env = self._asset("environment.png", "environment")
        self.db.set_character_reference("monu_v1", char["id"])
        with self.assertRaisesRegex(ValueError, "Approve the character"):
            self.db.approved_series_references("monu_v1", env["id"])
        self.db.approve_character("monu_v1", char["sha256"])
        with self.assertRaisesRegex(ValueError, "approved environment"):
            self.db.approved_series_references("monu_v1", env["id"])
        self.db.approve_asset(env["id"], env["sha256"])
        self.assertEqual(len(self.db.approved_series_references("monu_v1", env["id"])), 2)
        Path(char["path"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.db.approved_series_references("monu_v1", env["id"])

    def test_paid_reservation_persists_and_blocks_duplicate(self):
        project = self.db.project("storybook_test")
        shot_id = project["shots"][0]["id"]
        request = {"model": "MiniMax-H3", "prompt": "A paper windmill turns.", "source_revision": project["shots"][0]["revision"]}
        approval = confirmation_text(project["id"], shot_id, request, 80)
        job = self.db.reserve_job(project["id"], shot_id, request, 80, 200, approval)
        self.assertEqual(job["state"], "submission_unknown")
        self.db.update_job(job["id"], state="submitted", remote_task_id="remote-123")
        reopened = StudioDatabase(self.root / "studio.sqlite3")
        self.assertEqual(reopened.job(job["id"])["remote_task_id"], "remote-123")
        with self.assertRaisesRegex(ValueError, "unresolved generation"):
            reopened.reserve_job(project["id"], shot_id, request, 80, 200, approval)
        new_approval = confirmation_text(project["id"], shot_id, request, 80, True)
        with self.assertRaisesRegex(ValueError, "unresolved generation"):
            reopened.reserve_job(project["id"], shot_id, request, 80, 200, new_approval, new_take=True)
        reopened.update_job(job["id"], state="failed")
        with self.assertRaisesRegex(ValueError, "Duplicate request"):
            reopened.reserve_job(project["id"], shot_id, request, 80, 200, approval)
        second = reopened.reserve_job(project["id"], shot_id, request, 80, 200, new_approval, new_take=True)
        self.assertNotEqual(job["id"], second["id"])
        reopened.update_job(second["id"], state="failed")
        with self.assertRaisesRegex(ValueError, "budget"):
            reopened.reserve_job(project["id"], shot_id, request, 80, 200, new_approval, new_take=True)

    def test_confirmation_must_match_exact_shot_and_cost(self):
        shot = self.db.project("storybook_test")["shots"][0]["id"]
        with self.assertRaisesRegex(ValueError, "confirm"):
            self.db.reserve_job("storybook_test", shot, {"prompt": "test"}, 80, 100, "yes")

    def test_confirmation_changes_when_prompt_or_reference_changes(self):
        project = self.db.project("storybook_test")
        shot = project["shots"][0]
        original = {"prompt": "walk", "source_revision": shot["revision"], "references": [{"sha256": "first"}]}
        changed = {**original, "references": [{"sha256": "second"}]}
        approval = confirmation_text(project["id"], shot["id"], original, 80)
        with self.assertRaisesRegex(ValueError, "dry check"):
            self.db.reserve_job(project["id"], shot["id"], changed, 80, 200, approval)
        edited = {k: v for k, v in shot.items() if k not in {"id", "ordinal", "revision", "selected_job_id"}}
        edited["action"] = "Monu runs."
        self.db.update_shot(project["id"], shot["id"], edited)
        with self.assertRaisesRegex(ValueError, "shot changed"):
            self.db.reserve_job(project["id"], shot["id"], original, 80, 200, approval)

    def test_edited_shot_does_not_auto_select_old_job(self):
        project = self.db.project("storybook_test")
        shot = project["shots"][0]
        request = {"prompt": "walk", "source_revision": shot["revision"]}
        approval = confirmation_text(project["id"], shot["id"], request, 80)
        job = self.db.reserve_job(project["id"], shot["id"], request, 80, 200, approval)
        edited = {k: v for k, v in shot.items() if k not in {"id", "ordinal", "revision", "selected_job_id"}}
        edited["action"] = "Monu runs."
        self.db.update_shot(project["id"], shot["id"], edited)
        self.db.update_job(job["id"], state="completed", output_path=str(self.root / "clip.mp4"))
        self.assertIsNone(self.db.project(project["id"])["shots"][0]["selected_job_id"])

    def test_add_reorder_shots_and_share_continuity(self):
        project = self.db.project("storybook_test")
        data = {k: v for k, v in project["shots"][0].items() if k not in {"id", "ordinal", "revision", "selected_job_id"}}
        data["title"] = "Second shot"
        updated = self.db.add_shot(project["id"], data)
        added_id = updated["shots"][1]["id"]
        moved = self.db.move_shot(project["id"], added_id, -1)
        self.assertEqual([s["title"] for s in moved["shots"]], ["Second shot", "Monu and the paper windmill"])
        self.db.add_note("location", "The village tree has a wooden bench.")
        reopened = StudioDatabase(self.root / "studio.sqlite3")
        self.assertEqual(reopened.notes()[0]["entry"], "The village tree has a wooden bench.")


if __name__ == "__main__":
    unittest.main()
