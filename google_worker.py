"""Isolated Google SDK process. Secrets arrive only via environment or stdin."""

import os
import json
import sys
import logging
import base64
import re
from pathlib import Path
from google import genai
from google.genai import types
from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession

OMNI = "gemini-omni-1.2-flash"
VEO = "veo-3.1-generate-001"
TEXT = "gemini-3.6-flash"
FREE_TEXT = ("gemini-3.5-flash-lite", TEXT)


class PublicError(Exception):
    pass


def project_key():
    """Read one literal setting inside this short-lived worker only."""
    path = Path.cwd() / ".env"
    if not path.is_file() or path.resolve().parent != Path(__file__).resolve().parent:
        return None
    matches = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if re.match(r"^\s*(?:export\s+)?GEMINI_API_KEY\s*=", line):
            match = re.fullmatch(
                r"""\s*(?:export\s+)?GEMINI_API_KEY\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s#'"]+))\s*(?:#.*)?""",
                line,
            )
            if not match:
                raise PublicError("Check GEMINI_API_KEY syntax in .env.")
            matches.append(next(v for v in match.groups() if v))
    if len(matches) > 1:
        raise PublicError("Remove duplicate GEMINI_API_KEY entries in .env.")
    return matches[0] if matches else None


def connect(a):
    key = (
        a.get("key")
        or (
            project_key()
            if not a.get("path") and a.get("mode") != "Service account"
            else None
        )
        or os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
    )
    path = a.get("path") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    mode = a.get("mode", "Auto")
    if mode == "Auto":
        if a.get("path") and a.get("key"):
            raise PublicError("Choose either API key or service account.")
        if a.get("path") and not a.get("key"):
            mode = "Service account"
        elif a.get("key") or key and not path:
            mode = "API key"
        elif path and not key:
            mode = "Service account"
        elif key and path:
            raise PublicError("Select one authentication method explicitly.")
    service = mode == "Service account"
    opts = types.HttpOptions(
        api_version="v1" if service else "v1beta",
        timeout=180000,
        retry_options=types.HttpRetryOptions(attempts=1),
    )
    if service:
        if (
            not path
            or not Path(path).is_absolute()
            or str(path).startswith(("\\\\", "//"))
        ):
            raise PublicError("Provide an absolute local service-account JSON path.")
        f = Path(path).resolve()
        if f.is_relative_to(Path(__file__).resolve().parent) or not f.is_file():
            raise PublicError(
                "Use an existing service account file outside the project."
            )
        info = json.loads(f.read_text(encoding="utf-8-sig"))
        if (
            info.get("type") != "service_account"
            or info.get("token_uri") != "https://oauth2.googleapis.com/token"
            or info.get("universe_domain", "googleapis.com") != "googleapis.com"
        ):
            raise PublicError(
                "Expected a Google service account with the standard OAuth endpoint."
            )
        cred = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        project = (
            a.get("project")
            or os.getenv("GOOGLE_CLOUD_PROJECT")
            or info.get("project_id")
        )
        region = a.get("region") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
        if not re.fullmatch("[a-z0-9-]+", project or "") or not re.fullmatch(
            "[a-z0-9-]+", region
        ):
            raise PublicError("Invalid project ID or location.")
        return (
            genai.Client(
                vertexai=True,
                credentials=cred,
                project=project,
                location=region,
                http_options=opts,
            ),
            cred,
            project,
        )
    if not key or mode != "API key":
        raise PublicError(
            "No Google credential configured. Set a Gemini key or external service account."
        )
    return genai.Client(vertexai=False, api_key=key, http_options=opts), None, None


def discover(client, cred, project):
    models = list(client.models.list(config={"query_base": True} if cred else None))
    ids = {m.name.split("/")[-1] for m in models if m.name}
    text = {
        m.name.split("/")[-1]
        for m in models
        if m.name and "generateContent" in (m.supported_actions or [])
    }
    billing = "Unknown • check billing and limits in AI Studio"
    quota = "Unavailable"
    if cred:
        billing = "Unknown • check Cloud Billing"
        session = AuthorizedSession(cred)
        try:
            b = session.get(
                f"https://cloudbilling.googleapis.com/v1/projects/{project}/billingInfo",
                timeout=10,
            )
            if b.ok:
                billing = "Enabled" if b.json().get("billingEnabled") else "Disabled"
            q = session.get(
                f"https://cloudquotas.googleapis.com/v1/projects/{project}/locations/global/services/aiplatform.googleapis.com/quotaInfos",
                timeout=10,
            )
            if q.ok:
                entries = [
                    x for x in q.json().get("quotaInfos", []) if "veo" in str(x).lower()
                ]
                quota = f"{len(entries)} Veo quota entries on first page. Remaining capacity unknown."
        except Exception:
            pass
        finally:
            session.close()
        if VEO not in ids:
            try:
                if client.models.get(model=VEO).name.split("/")[-1] == VEO:
                    ids.add(VEO)
            except Exception:
                pass
        if client._api_client.location != "us-central1":
            ids.discard(VEO)
            quota += " Veo requires us-central1."
    return dict(
        models=sorted(ids),
        free_text=[m for m in FREE_TEXT if m in text and not cred],
        video=[m for m in sorted(ids) if m.startswith(("veo-", "gemini-omni-"))],
        auth="Enterprise" if cred else "Gemini API",
        billing=billing,
        quota=quota,
    )


def handle(req, client, cred, project):
    action = req["action"]
    if action == "discover":
        return discover(client, cred, project)
    if action == "plan":
        selected = req.get("model", TEXT)
        if selected not in FREE_TEXT or (cred and req.get("free_only")):
            raise PublicError(
                "Free planning requires a supported Gemini Developer API text model."
            )
        result = client.models.generate_content(
            model=selected,
            contents=req["prompt"],
            config=types.GenerateContentConfig(
                max_output_tokens=8192,
                response_mime_type="application/json",
                automatic_function_calling={"disable": True},
            ),
        )
        return {"text": result.text}
    model = req["model"]
    if model != (VEO if cred else OMNI):
        raise PublicError("Wrong credential type for the selected model.")
    if action == "submit":
        ref = req.get("image")
        if model == OMNI:
            content = [dict(type="text", text=req["prompt"])]
            if ref:
                content.insert(0, dict(type="image", mime_type="image/png", data=ref))
            obj = client.interactions.create(
                model=model,
                input=content,
                background=True,
                store=True,
                response_format=dict(
                    type="video",
                    delivery="inline",
                    duration=str(req["duration"]) + "s",
                    resolution="720p",
                    aspect_ratio=req["ratio"],
                ),
            )
            return {"id": obj.id}
        args = dict(
            number_of_videos=1,
            aspect_ratio=req["ratio"],
            resolution="720p",
            duration_seconds=req["duration"],
            generate_audio=True,
        )
        extra = {}
        if ref:
            image = types.Image(
                image_bytes=base64.b64decode(ref), mime_type="image/png"
            )
            if req.get("first"):
                extra["image"] = image
            else:
                args["reference_images"] = [
                    types.VideoGenerationReferenceImage(
                        image=image, reference_type="asset"
                    )
                ]
        op = client.models.generate_videos(
            model=model,
            prompt=req["prompt"],
            config=types.GenerateVideosConfig(**args),
            **extra,
        )
        return {"id": op.name}
    if action != "poll":
        raise PublicError("Unsupported operation")
    if model == OMNI:
        obj = client.interactions.get(req["id"])
        status = str(getattr(obj.status, "value", obj.status)).lower()
        if status in (
            "failed",
            "cancelled",
            "canceled",
            "incomplete",
            "requires_action",
            "budget_exceeded",
            "requires_continuation",
        ):
            return {"state": "failed"}
        if status != "completed":
            return {"state": "pending"}
        data = obj.output_video.data if obj.output_video else None
        if isinstance(data, bytes):
            data = data.decode("ascii")
    else:
        op = client.operations.get(types.GenerateVideosOperation(name=req["id"]))
        if not op.done:
            return {"state": "pending"}
        if op.error or not op.response or not op.response.generated_videos:
            return {"state": "failed"}
        video = op.response.generated_videos[0].video
        data = (
            base64.b64encode(video.video_bytes).decode()
            if video and video.video_bytes
            else None
        )
    return {"state": "complete", "data": data} if data else {"state": "failed"}


def main():
    logging.disable(logging.CRITICAL)
    for name in list(os.environ):
        if name.endswith("_BASE_URL") or name in (
            "GOOGLE_GENAI_USE_VERTEXAI",
            "GOOGLE_GENAI_USE_ENTERPRISE",
            "GOOGLE_GENAI_API_VERSION",
        ):
            os.environ.pop(name, None)
    try:
        req = json.load(sys.stdin)
        if req["action"] == "submit" and req.get("model") == OMNI:
            raise PublicError("Free tier protection blocks Omni video generation.")
        if req["action"] == "plan":
            req["free_only"] = True
        client, cred, project = connect(req.pop("auth"))
        with client:
            result = handle(req, client, cred, project)
    except PublicError as exc:
        result = {"error": str(exc)}
    except Exception as exc:
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if "CERTIFICATE_VERIFY_FAILED" in str(exc):
            code = "tls"
        result = {
            "error": {
                "tls": "Google TLS certificate verification failed. Check system date and trust store.",
                400: "Google rejected request parameters.",
                401: "Authentication failed.",
                403: "Permission, billing or region denied.",
                404: "Model or operation unavailable.",
                429: "Quota or rate limit reached.",
            }.get(
                code,
                "Google SDK request failed. Check credentials, connection and operation status.",
            )
        }
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
