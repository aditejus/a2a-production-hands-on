"""Lecture 7.1 - Read A2A errors: what went wrong, and whose fault it is.

Run:  uv run s07_production/l7_1_errors.py
Seven broken requests, raw JSON-RPC, so you see the real error code and message. Each one maps to a
different fix: fix YOUR request (retrying won't help) vs. the agent/network (retry may help).
"""
import httpx

from a2alab import agents
from a2alab.app import make_app
from a2alab.serve import port, running, url

BASE = url(1)
MSG = {"role": "ROLE_USER", "messageId": "e-1", "parts": [{"text": "Berlin to Lisbon"}]}
CASES = [
    ("unknown method", {"method": "SendMail", "params": {}}),
    ("message with no parts", {"method": "SendMessage", "params": {"message": {**MSG, "parts": []}}}),
    ("task that does not exist", {"method": "GetTask", "params": {"id": "no-such-task"}}),
    ("cancel a task that does not exist", {"method": "CancelTask", "params": {"id": "no-such-task"}}),
    ("streaming on a non-streaming agent", {"method": "SendStreamingMessage", "params": {"message": MSG}}),
    ("push config on an agent without push", {"method": "CreateTaskPushNotificationConfig",
                                              "params": {"taskId": "t1", "url": "https://example.com/hook"}}),
]

with running((make_app(agents.flights_card(BASE), agents.FlightsAgent()), port(1))):
    for i, (what, body) in enumerate(CASES, 1):
        r = httpx.post(BASE + "/", json={"jsonrpc": "2.0", "id": i, **body}, headers={"A2A-Version": "1.0"})
        err = r.json().get("error", {})
        print(f"{i}. {what:38} HTTP {r.status_code}  code {err.get('code')}  {err.get('message', '')[:70]}")
    r = httpx.post(BASE + "/", content=b"{not json", headers={"Content-Type": "application/json"})
    err = r.json().get("error", {})
    print(f"7. {'broken JSON':38} HTTP {r.status_code}  code {err.get('code')}  {err.get('message', '')[:70]}")
