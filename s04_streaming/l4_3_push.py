"""Lecture 4.3 - Push notifications: the agent calls YOU when the task changes.

Run:  uv run s04_streaming/l4_3_push.py
For jobs that take minutes or hours, don't hold a connection open. Give the agent a webhook URL in the
request. The client sends and leaves; the agent POSTs every update to the webhook.
"""
import asyncio

from a2a.types import TaskPushNotificationConfig

from a2alab import agents, webhook
from a2alab.app import make_app
from a2alab.client import STATE, open_client, request
from a2alab.serve import port, running, url

HOOK = url(8) + "/hook"
hook_app, inbox = webhook.receiver(expected_token="hook-secret-1")


async def main():
    cfg = TaskPushNotificationConfig(url=HOOK, token="hook-secret-1")
    async with open_client(url(4), push_config=cfg) as c:
        async for r in c.send_message(request("Report: Berlin to Lisbon on 2027-03-12 for 3 nights",
                                              return_immediately=True)):
            task = r.task
    print(f"client sent the job and closed. task={task.id[:8]}... state={STATE[task.status.state]}")
    print("waiting for the agent to call our webhook", HOOK)
    for _ in range(50):
        await asyncio.sleep(0.2)
        if inbox and "completed" in webhook.summarize(inbox[-1]["body"]):
            break
    print(f"\nwebhook received {len(inbox)} notifications:")
    for i, n in enumerate(inbox, 1):
        print(f"  {i:2}. token={n['token']}  {webhook.summarize(n['body'])}")


with running((make_app(agents.report_card(url(4), push=True), agents.ReportAgent(0.4), push=True), port(4)),
             (hook_app, port(8))):
    asyncio.run(main())
