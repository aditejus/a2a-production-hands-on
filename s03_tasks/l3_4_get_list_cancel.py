"""Lecture 3.4 - Long jobs: start, check later, list, cancel.

Run:  uv run s03_tasks/l3_4_get_list_cancel.py
With return_immediately the agent answers at once with a task id while the work goes on. You then
poll GetTask, see every task with ListTasks, and stop one with CancelTask.
"""
import asyncio
import time

from a2a.types import CancelTaskRequest, GetTaskRequest, ListTasksRequest

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import STATE, open_client, parts_text, request
from a2alab.serve import port, running, url

TRIP = "Report: Berlin to Lisbon on 2027-03-12 for 3 nights"


async def main():
    async with open_client(url(4)) as c:
        t0 = time.perf_counter()
        async for r in c.send_message(request(TRIP, return_immediately=True)):
            task = r.task
        print(f"1) sent, got task back after {time.perf_counter() - t0:.2f} s, state={STATE[task.status.state]}")

        print("2) poll GetTask every 0.5 s")
        while True:
            await asyncio.sleep(0.5)
            t = await c.get_task(GetTaskRequest(id=task.id))
            note = parts_text(t.status.message.parts) if t.status.HasField("message") else ""
            print(f"   ~ {time.perf_counter() - t0:4.1f} s  {STATE[t.status.state]:10} {note}")  # '~' = live line
            if STATE[t.status.state] in ("completed", "failed", "canceled", "rejected"):
                break
        print("   final state:", STATE[t.status.state])
        print("   result:", "".join(p.text for p in t.artifacts[0].parts))

        print("3) start a second report, then cancel it")
        async for r in c.send_message(request(TRIP, return_immediately=True)):
            second = r.task
        await asyncio.sleep(0.6)
        canceled = await c.cancel_task(CancelTaskRequest(id=second.id))
        print(f"   cancel -> state={STATE[canceled.status.state]} note='{parts_text(canceled.status.message.parts)}'")

        print("4) ListTasks")
        page = await c.list_tasks(ListTasksRequest(page_size=10))
        for t in page.tasks:
            print(f"   {t.id[:8]}...  {STATE[t.status.state]}")
        print(f"   {len(page.tasks)} tasks on this agent")


with running((make_app(agents.report_card(url(4), streaming=False), agents.ReportAgent(0.4)), port(4))):
    asyncio.run(main())
