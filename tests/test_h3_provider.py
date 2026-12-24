import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import httpx

from backend.h3 import H3Error, MiniMaxH3Provider, SubmissionUnknown, build_payload, estimate_usd


class MiniMaxProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.image = self.root / "monu.png"
        self.image.write_bytes(b"example reference content")
        self.request = {"model": "MiniMax-H3", "prompt": "A character walks.",
                        "resolution": "768P", "duration": 10, "ratio": "16:9", "references": []}

    def tearDown(self):
        self.temp.cleanup()

    def test_reference_request_uses_documented_role_and_silent_video(self):
        ref = {"kind": "image", "role": "reference_image", "path": str(self.image)}
        payload, metadata = build_payload({**self.request, "references": [ref]}, [self.root])
        self.assertFalse(payload["generate_audio"])
        self.assertEqual(payload["content"][1]["role"], "reference_image")
        self.assertTrue(payload["content"][1]["image_url"]["url"].startswith("data:image/png;base64,"))
        self.assertEqual(len(metadata[0]["sha256"]), 64)
        self.assertEqual(estimate_usd({**self.request, "references": [ref]}), Decimal("0.80"))

    def test_keyframes_and_references_cannot_be_mixed(self):
        refs = [{"kind": "image", "role": role, "path": str(self.image)}
                for role in ("first_frame", "reference_image")]
        with self.assertRaisesRegex(H3Error, "cannot be combined"):
            build_payload({**self.request, "references": refs}, [self.root])

    def test_changed_and_outside_references_are_rejected(self):
        ref = {"kind": "image", "role": "reference_image", "path": str(self.image), "sha256": "wrong"}
        with self.assertRaisesRegex(H3Error, "changed"):
            build_payload({**self.request, "references": [ref]}, [self.root])
        with self.assertRaisesRegex(H3Error, "inside"):
            build_payload({**self.request, "references": [ref]}, [self.root / "other"])

    def test_create_and_status_follow_official_endpoints(self):
        seen = []
        def handler(request):
            seen.append((request.method, request.url.path))
            if request.method == "POST":
                self.assertEqual(json.loads(request.content)["duration"], 10)
                return httpx.Response(200, json={"task_id": "task-123"})
            return httpx.Response(200, json={"task": {"id": "task-123", "status": "running"}})
        client = httpx.Client(transport=httpx.MockTransport(handler))
        provider = MiniMaxH3Provider(api_key="test-key", client=client)
        payload, _ = build_payload(self.request, [self.root])
        task_id = provider.submit(payload)
        self.assertEqual(task_id, "task-123")
        self.assertEqual(provider.status(task_id)["status"], "running")
        self.assertEqual(seen, [("POST", "/v2/video_generation"), ("GET", "/v2/query/video_generation/task-123")])

    def test_ambiguous_submission_is_never_retried(self):
        calls = []
        def handler(request):
            calls.append(request)
            raise httpx.ReadTimeout("timeout", request=request)
        provider = MiniMaxH3Provider(api_key="test-key", client=httpx.Client(transport=httpx.MockTransport(handler)))
        payload, _ = build_payload(self.request, [self.root])
        with self.assertRaises(SubmissionUnknown):
            provider.submit(payload)
        self.assertEqual(len(calls), 1)

    def test_status_retry_is_bounded(self):
        replies = iter([httpx.Response(503), httpx.Response(200, json={"task": {"status": "succeeded"}})])
        waits = []
        provider = MiniMaxH3Provider(api_key="test-key", client=httpx.Client(transport=httpx.MockTransport(lambda _: next(replies))))
        self.assertEqual(provider.status("123", wait=waits.append)["status"], "succeeded")
        self.assertEqual(waits, [1])


if __name__ == "__main__":
    unittest.main()
