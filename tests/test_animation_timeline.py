import math
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from pydantic import ValidationError

import backend.main as api
from backend.animation_library import SUPPORTED_ACTIONS, blink_amount, sample_pose
from backend.animation_planner import generate_animation_plan
from backend.animation_schema import AnimationPlan
from backend.database import StudioDatabase
from backend.media import subtitles_srt


def example(shot_id="storybook_test_1"):
    return {"shot_id": shot_id, "duration_seconds": 10, "environment_id": "village_pending",
            "characters": [{"character_id": "monu_v1", "position": {"x": 0.4, "y": 0.8}, "facing": "right",
                            "actions": [{"animation": "walk", "start": 0, "end": 5, "travel_x": 0.2},
                                        {"animation": "wave", "start": 5, "end": 10}],
                            "emotions": [{"time": 0, "expression": "happy"}]}],
            "camera": {"movement": "side_tracking", "easing": "smooth"}, "lighting": "MORNING",
            "narration": "नमस्ते", "dialogue": "", "object_interactions": [],
            "environmental_motion": ["leaves"], "transition": "cut"}


class TimelineTests(unittest.TestCase):
    def test_rejects_unknown_actions_code_and_overlapping_events(self):
        bad = example()
        bad["characters"][0]["actions"][0]["animation"] = "execute_shell"
        with self.assertRaises(ValidationError):
            AnimationPlan.model_validate(bad)
        bad = example()
        bad["characters"][0]["actions"][1]["start"] = 4
        with self.assertRaises(ValidationError):
            AnimationPlan.model_validate(bad)
        bad = example()
        bad["python_code"] = "unexpected"
        with self.assertRaises(ValidationError):
            AnimationPlan.model_validate(bad)

    def test_walk_moves_individual_limbs_and_blink_is_independent(self):
        pose = sample_pose("walk", 0.3, 2)
        self.assertNotEqual(pose["left_upper_leg"], 0)
        self.assertAlmostEqual(pose["left_upper_leg"], -pose["right_upper_leg"])
        self.assertAlmostEqual(pose["left_upper_arm"], -pose["right_upper_arm"])
        self.assertGreater(blink_amount(1.3), 0.9)
        self.assertEqual(blink_amount(0), 0)
        self.assertTrue(all(math.isfinite(v) for action in SUPPORTED_ACTIONS for v in sample_pose(action, 0.5, 2).values()))

    def test_plan_is_bound_to_shot_revision_and_preserves_pilot(self):
        with tempfile.TemporaryDirectory() as folder:
            db = StudioDatabase(Path(folder) / "db.sqlite3")
            pilot = db.project("monu_bird_pilot_v2")
            self.assertEqual(sum(s["duration"] for s in pilot["shots"]), 30)
            self.assertIn("प्यासी नन्ही चिड़िया", pilot["shots"][0]["narration"])
            self.assertIn("छोटी सी मदद", subtitles_srt(pilot["shots"]))
            shot = db.project("storybook_test")["shots"][0]
            saved = db.save_animation_plan("storybook_test", shot["id"], shot["revision"], example(shot["id"]))
            self.assertFalse(saved["stale"])
            data = {k: v for k, v in shot.items() if k not in {"id", "ordinal", "revision", "selected_job_id"}}
            data["action"] = "Monu turns around."
            db.update_shot("storybook_test", shot["id"], data)
            self.assertTrue(db.animation_plan("storybook_test", shot["id"])["stale"])
            with self.assertRaisesRegex(ValueError, "changed"):
                db.save_animation_plan("storybook_test", shot["id"], shot["revision"], example(shot["id"]))

    def test_local_model_repairs_invalid_json_once_and_cannot_replace_narration(self):
        requests = []
        def handler(request):
            requests.append(request)
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "qwen2.5:1.5b", "details": {"format": "gguf"}}]})
            if len(requests) == 2:
                return httpx.Response(200, json={"message": {"content": "not json"}})
            if len(requests) == 3:
                response = {"walk": True, "crouch": False, "stand": False, "pour_water": False, "wave": True}
            else:
                response = {"expression": "happy", "end_expression": "curious", "camera": "side_tracking",
                            "leaves": True, "grass": False, "clouds": False}
            return httpx.Response(200, json={"message": {"content": json.dumps(response)}})
        shot = {"id": "storybook_test_1", "duration": 10, "narration": "मूल कहानी", "dialogue": "",
                "action": "Walk and wave.", "character_ids": ["monu_v1"]}
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            result = generate_animation_plan(shot, client=client)
        self.assertTrue(result["repaired"])
        self.assertEqual(result["plan"]["narration"], "मूल कहानी")
        self.assertEqual([a["animation"] for a in result["plan"]["characters"][0]["actions"]], ["walk", "wave"])
        self.assertEqual([r.url.path for r in requests], ["/api/tags", "/api/chat", "/api/chat", "/api/chat"])
        self.assertTrue(all(r.url.host == "127.0.0.1" for r in requests))

    def test_unknown_animation_is_never_accepted_after_bounded_repair(self):
        requests = []
        def handler(request):
            requests.append(request)
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "qwen2.5:1.5b", "details": {"format": "gguf"}}]})
            bad = {"actions": ["arbitrary_code"], "expression": "happy", "end_expression": "happy",
                   "camera": "locked", "environmental_motion": []}
            return httpx.Response(200, json={"message": {"content": json.dumps(bad)}})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with self.assertRaisesRegex(ValueError, "one repair"):
                generate_animation_plan({"id": "storybook_test_1", "duration": 10}, client=client)
        self.assertEqual(len(requests), 3)

    def test_plan_api_saves_valid_data_and_rejects_unknown_actions(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = StudioDatabase(root / "studio.sqlite3")
            shot = db.project("storybook_test")["shots"][0]
            with patch.object(api, "ROOT", root):
                client = TestClient(api.create_app(db))
                endpoint = f"/api/projects/storybook_test/shots/{shot['id']}/animation-plan"
                bad = example(shot["id"])
                bad["characters"][0]["actions"][0]["animation"] = "teleport"
                self.assertEqual(client.put(endpoint, json={"source_revision": shot["revision"], "plan": bad}).status_code, 422)
                self.assertIsNone(client.get(endpoint).json()["plan"])
                result = client.put(endpoint, json={"source_revision": shot["revision"], "plan": example(shot["id"])})
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(result.json()["plan"]["characters"][0]["actions"][0]["animation"], "walk")
                suggested = example(shot["id"])
                suggested["characters"][0]["actions"][0]["animation"] = "idle"
                suggested["characters"][0]["actions"][0]["travel_x"] = 0
                with patch.object(api, "generate_animation_plan", return_value={"plan": suggested, "repaired": False, "timing_note": "review"}):
                    draft = client.post(endpoint + "/generate", json={"model": "qwen2.5:1.5b"})
                self.assertTrue(draft.json()["draft"])
                self.assertEqual(draft.json()["plan"]["characters"][0]["actions"][0]["animation"], "idle")
                self.assertEqual(client.get(endpoint).json()["plan"]["characters"][0]["actions"][0]["animation"], "walk")
                client.close()


if __name__ == "__main__":
    unittest.main()
