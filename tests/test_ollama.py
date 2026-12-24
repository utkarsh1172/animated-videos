import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import backend.main as studio_api
from backend.database import StudioDatabase
from backend.gemini import generate_screenplay
from backend.ollama import generate_local_screenplay


def screenplay(count=2):
    shot = {"title": "A path", "environment": "A village lane", "action": "Monu walks.",
            "emotion": "Happy", "camera": "Tracks beside him", "dialogue": "नमस्ते!", "preset": "AFTERNOON"}
    return {"title": "मोनू की सैर", "synopsis": "मोनू घूमने जाता है।", "continuity": "Same village",
            "next_episode_hook": "Another adventure", "shots": [dict(shot) for _ in range(count)]}


class OllamaProviderTests(unittest.TestCase):
    def test_local_model_uses_documented_endpoints_and_preserves_hindi(self):
        seen = []
        def handler(request):
            seen.append(request)
            self.assertEqual(request.url.host, "127.0.0.1")
            self.assertNotIn("authorization", request.headers)
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "qwen2.5:3b", "details": {"format": "gguf"}}]})
            payload = json.loads(request.content)
            self.assertEqual(request.url.path, "/api/chat")
            self.assertEqual(payload["model"], "qwen2.5:3b")
            self.assertFalse(payload["stream"])
            self.assertEqual(payload["format"]["properties"]["shots"]["minItems"], 2)
            self.assertIn("The village has a banyan tree", payload["messages"][0]["content"])
            return httpx.Response(200, json={"message": {"content": json.dumps(screenplay(), ensure_ascii=False)}})

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            story = generate_local_screenplay({"title": "Walk", "idea": "village", "duration": 11,
                                               "series_notes": ["The village has a banyan tree"]}, "qwen2.5:3b", client)
        self.assertEqual([s["duration"] for s in story["shots"]], [6, 5])
        self.assertEqual(story["shots"][0]["dialogue"], "नमस्ते!")
        self.assertEqual([r.url.path for r in seen], ["/api/tags", "/api/chat"])

    def test_missing_model_and_cloud_model_never_start_generation(self):
        requests = []
        def handler(request):
            requests.append(request)
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:3b", "details": {"format": "cloud"}}]})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with self.assertRaisesRegex(ValueError, "not installed"):
                generate_local_screenplay({"duration": 10}, "qwen2.5:3b", client)
            with self.assertRaisesRegex(ValueError, "supported local"):
                generate_local_screenplay({"duration": 10}, "qwen3:cloud", client)
        self.assertEqual([r.url.path for r in requests], ["/api/tags"])

    def test_invalid_shot_count_is_rejected(self):
        def handler(request):
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "llama3.2:3b", "details": {"format": "gguf"}}]})
            return httpx.Response(200, json={"message": {"content": json.dumps(screenplay(1))}})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with self.assertRaisesRegex(ValueError, "wrong number of shots"):
                generate_local_screenplay({"duration": 11}, "llama3.2:3b", client)

    def test_offline_ollama_produces_actionable_error(self):
        def handler(request):
            raise httpx.ConnectError("offline", request=request)
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with self.assertRaisesRegex(ValueError, "Start the local Ollama app"):
                generate_local_screenplay({"duration": 10}, "qwen2.5:3b", client)

    def test_warns_when_hindi_draft_is_in_english_and_clears_none_dialogue(self):
        result = screenplay(1)
        result["synopsis"] = "Monu meets a friend."
        result["shots"][0]["dialogue"] = "None"
        def handler(request):
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "qwen2.5:1.5b", "details": {"format": "gguf"}}]})
            return httpx.Response(200, json={"message": {"content": json.dumps(result)}})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            draft = generate_local_screenplay({"duration": 10, "language": "Hindi"}, "qwen2.5:1.5b", client)
        self.assertTrue(draft["language_warnings"])
        self.assertEqual(draft["shots"][0]["dialogue"], "")

    def test_local_api_saves_screenplay_without_gemini(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = StudioDatabase(root / "studio.sqlite3")
            result = screenplay(2)
            result["shots"][0]["duration"] = 6
            result["shots"][1]["duration"] = 5
            with patch.object(studio_api, "ROOT", root), \
                 patch.object(studio_api, "generate_local_screenplay", return_value=result) as local, \
                 patch.object(studio_api, "generate_screenplay", side_effect=AssertionError("Gemini must not be called")):
                client = TestClient(studio_api.create_app(db))
                response = client.post("/api/stories/generate-local", json={"title": "Walk", "idea": "village", "duration": 11,
                                                                              "local_model": "llama3.2:3b"})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["story_provider"], "ollama")
                self.assertEqual(sum(s["duration"] for s in response.json()["shots"]), 11)
                self.assertEqual(local.call_args.args[1], "llama3.2:3b")
                second = client.post("/api/stories/generate-local", json={"title": "Walk", "idea": "village", "duration": 11})
                self.assertEqual(second.status_code, 200, second.text)
                self.assertEqual(local.call_args.args[1], "qwen2.5:1.5b")
                client.close()

    def test_gemini_still_accepts_valid_screenplay(self):
        story = screenplay(1)
        story["shots"][0]["duration"] = 10
        def handler(request):
            self.assertEqual(request.url.host, "generativelanguage.googleapis.com")
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(story)}]}}]})
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), httpx.Client(transport=httpx.MockTransport(handler)) as client:
            result = generate_screenplay({"duration": 10, "confirm_text_submission": True}, client)
        self.assertEqual(result["shots"][0]["duration"], 10)


if __name__ == "__main__":
    unittest.main()
