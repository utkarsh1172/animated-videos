"""Run inside .google. Stop SDK requests at the HTTP transport."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import offline  # noqa: F401
from google_worker import (
    connect,
    handle,
    OMNI,
    VEO,
    genai,
    types,
    project_key,
    PublicError,
)
from google.oauth2.credentials import Credentials
import httpx2
from unittest.mock import patch

with (
    patch("google_worker.Path.is_file", return_value=True),
    patch("google_worker.Path.resolve", return_value=Path.cwd() / "fixture"),
):
    with patch(
        "google_worker.Path.read_text",
        return_value='export GEMINI_API_KEY = "fixture-only" # test',
    ):
        assert project_key() == "fixture-only"
    with patch(
        "google_worker.Path.read_text",
        return_value="GEMINI_API_KEY=a\nGEMINI_API_KEY=b",
    ):
        try:
            project_key()
        except PublicError:
            pass
        else:
            raise AssertionError("duplicate entries must fail")


class Captured(Exception):
    pass


def capture(self, request, *args, **kwargs):
    requests.append(
        (request.method, request.url.path, json.loads(request.content or b"{}"))
    )
    raise Captured


with patch.object(httpx2.Client, "send", capture):
    for model in (OMNI, VEO):
        credentials = Credentials("offline-test") if model == VEO else None
        c = (
            genai.Client(
                vertexai=True,
                credentials=credentials,
                project="test",
                location="us-central1",
                http_options=types.HttpOptions(
                    api_version="v1", retry_options=types.HttpRetryOptions(attempts=1)
                ),
            )
            if credentials
            else connect(dict(key="offline-test"))[0]
        )
        with c:
            for selection in ["submit", "poll"] + (
                ["gemini-3.6-flash", "gemini-3.5-flash-lite"] if model == OMNI else []
            ):
                action = "plan" if selection.startswith("gemini-") else selection
                requests = []
                try:
                    handle(
                        dict(
                            action=action,
                            model=selection if action == "plan" else model,
                            prompt="test",
                            duration=8,
                            ratio="16:9",
                            image="eA==",
                            id="sample"
                            if model == OMNI
                            else "projects/test/locations/us-central1/publishers/google/models/veo-3.1-generate-001/operations/123",
                        ),
                        c,
                        credentials,
                        "test",
                    )
                except Captured:
                    pass
                assert len(requests) == 1
                method, path, body = requests[0]
                if action == "submit":
                    if model == OMNI:
                        assert (
                            path == "/v1beta/interactions"
                            and body["background"]
                            and body["response_format"]["duration"] == "8s"
                        )
                    else:
                        assert (
                            path.endswith(VEO + ":predictLongRunning")
                            and body["instances"][0]["referenceImages"]
                        )
                elif action == "poll":
                    assert path.endswith(
                        "/sample" if model == OMNI else ":fetchPredictOperation"
                    ), path
                else:
                    assert path.endswith(selection + ":generateContent")
print("Six SDK contracts verified without network access")
