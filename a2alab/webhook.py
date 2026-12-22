"""A tiny webhook receiver: the 'phone' an agent calls when a task changes (push notifications)."""
from __future__ import annotations

import hmac
import json

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route


def receiver(expected_token: str | None = None):
    """Returns (app, inbox). Every accepted POST to /hook is appended to inbox as a dict."""
    inbox: list[dict] = []
    rejected: list[dict] = []

    async def hook(request):
        token = request.headers.get("x-a2a-notification-token")
        body = json.loads(await request.body() or b"{}")
        if expected_token is not None and not hmac.compare_digest(token or "", expected_token):
            rejected.append({"token": token, "body": body})
            return JSONResponse({"error": "bad token"}, status_code=401)
        inbox.append({"token": token, "body": body})
        return JSONResponse({"ok": True})

    app = Starlette(routes=[Route("/hook", hook, methods=["POST"])])
    app.state.rejected = rejected
    return app, inbox


def summarize(body: dict) -> str:
    """One line per notification body (a StreamResponse as JSON)."""
    if "statusUpdate" in body:
        s = body["statusUpdate"]["status"]
        note = " ".join(p.get("text", "") for p in s.get("message", {}).get("parts", []))
        return f"status   {s['state'].removeprefix('TASK_STATE_').lower():10} {note}".rstrip()
    if "artifactUpdate" in body:
        a = body["artifactUpdate"]["artifact"]
        return f"artifact {a.get('name')}: " + " ".join(p.get("text", "") for p in a.get("parts", []))
    if "task" in body:
        return f"task     {body['task']['status']['state'].removeprefix('TASK_STATE_').lower()}"
    return "other    " + ",".join(body)
