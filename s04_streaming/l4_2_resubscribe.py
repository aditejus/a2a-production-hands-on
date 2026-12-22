"""Lecture 4.2 - Lost the connection? Resubscribe to the running task.

Run:  uv run s04_streaming/l4_2_resubscribe.py
We stream a report, 'lose' the connection after 3 events (the task keeps running on the agent), then
call SubscribeToTask with the task id and pick up the rest of the updates.
"""
import asyncio

from a2a.types import GetTaskRequest, SubscribeToTaskRequest

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import STATE, describe, open_client, request
from a2alab.serve import port, running, url


async def first_part(task_holder):
    async with open_client(url(4), streaming=True) as c:
        n = 0
        async for r in c.send_message(request("Report: Berlin to Lisbon on 2027-03-12 for 3 nights")):
            n += 1
            print("  " + describe(r))
            if r.HasField("task"):
                task_holder.append(r.task.id)
            if n == 3:
                print("  ...connection lost (we stop reading and close the client)")
                return


async def main():
    holder = []
    print("1) stream until the connection drops")
    await first_part(holder)
    task_id = holder[0]
    await asyncio.sleep(0.5)
    async with open_client(url(4), streaming=True) as c:
        t = await c.get_task(GetTaskRequest(id=task_id))
        print(f"2) the agent kept working: GetTask says '{STATE[t.status.state]}'")
        print("3) SubscribeToTask(id) and read the rest (first comes a snapshot of the task right now)")
        # '~' marks live lines: where the snapshot lands depends on your machine's speed
        n = 0
        async for r in c.subscribe(SubscribeToTaskRequest(id=task_id)):
            n += 1
            print("  ~ " + describe(r))
        print(f"  ~ {n} events after reconnecting")
        t = await c.get_task(GetTaskRequest(id=task_id))
    print(f"4) final state: {STATE[t.status.state]}, report: {''.join(p.text for p in t.artifacts[0].parts)}")


with running((make_app(agents.report_card(url(4), streaming=True), agents.ReportAgent(0.4)), port(4))):
    asyncio.run(main())
