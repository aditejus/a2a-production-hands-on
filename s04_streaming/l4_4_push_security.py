"""Lecture 4.4 - Secure your webhooks (both sides).

Run:  uv run s04_streaming/l4_4_push_security.py
Receiver side: accept a notification only if it carries the token you gave the agent.
Agent side: a caller chooses the webhook URL, so an attacker could point your agent at internal addresses
(cloud metadata 169.254.169.254, admin ports on localhost). Check every push URL before you accept it.
"""
import asyncio

import httpx
from a2a.types import TaskPushNotificationConfig
from a2a.utils.push_url_validator import validate_push_notification_url

from a2alab import agents, webhook
from a2alab.app import make_app
from a2alab.client import open_client, request
from a2alab.serve import port, running, url

ALLOWED = {url(8) + "/hook"}       # our own receiver (local demo); everything else gets the SDK check


async def push_url_ok(u: str) -> bool:
    if u in ALLOWED:
        return True
    return await validate_push_notification_url(u)    # blocks loopback, private, link-local, non-http


hook_app, inbox = webhook.receiver(expected_token="hook-secret-1")


async def main():
    print("A) receiver checks the token")
    for token in [None, "guess", "hook-secret-1"]:
        h = {"X-A2A-Notification-Token": token} if token else {}
        r = httpx.post(url(8) + "/hook", json={"statusUpdate": {"status": {"state": "TASK_STATE_COMPLETED"}}},
                       headers=h)
        print(f"   POST with token={token!s:14} -> HTTP {r.status_code}")

    print("\nB) agent checks the push URL a caller sends")
    targets = ["http://169.254.169.254/latest/meta-data/", "http://127.0.0.1:22/", "file:///etc/passwd",
               url(8) + "/hook"]
    for target in targets:
        cfg = TaskPushNotificationConfig(url=target, token="hook-secret-1")
        try:
            async with open_client(url(4), push_config=cfg) as c:
                async for r in c.send_message(request("Report: Berlin to Lisbon", return_immediately=True)):
                    pass
            print(f"   {target:42} -> accepted")
        except Exception as e:
            print(f"   {target:42} -> refused: {type(e).__name__}: {str(e)[:60]}")
    await asyncio.sleep(1.5)
    print(f"\nreceiver: {len(inbox)} accepted (1 test POST in A + {len(inbox) - 1} from the agent's job), "
          f"{len(hook_app.state.rejected)} rejected (no/bad token)")


with running((make_app(agents.report_card(url(4), push=True), agents.ReportAgent(0.2), push=True,
                       push_url_validator=push_url_ok), port(4)),
             (hook_app, port(8))):
    asyncio.run(main())
