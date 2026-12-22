"""Lecture 3.1 - Message or task? Two ways an agent can answer.

Run:  uv run s03_tasks/l3_1_message_vs_task.py
Flights answers with a plain MESSAGE: quick, nothing to track. Hotels answers with a TASK: it has an id,
a state that moves (submitted -> working -> completed) and an artifact (the result).
"""
import asyncio

from a2a.types import GetTaskRequest

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import STATE, describe, open_client, request
from a2alab.serve import port, running, url


async def main():
    print("1) Flights agent (answers with a message)")
    async with open_client(url(1), streaming=True) as c:
        async for r in c.send_message(request("Berlin to Lisbon on 2027-03-12")):
            print("   " + describe(r)[:100])
            print("   payload type:", r.WhichOneof("payload"), "| has a task id?", bool(r.message.task_id))

    print("\n2) Hotels agent (answers with a task), streamed so we see every state")
    last = None
    async with open_client(url(2), streaming=True) as c:
        async for r in c.send_message(request("Hotels in Lisbon for 3 nights")):
            print("   " + describe(r)[:100])
            last = r
        task = await c.get_task(GetTaskRequest(id=last.status_update.task_id))
    print(f"   task id      : {task.id}")
    print(f"   context id   : {task.context_id}")
    print(f"   final state  : {STATE[task.status.state]}")
    print(f"   history      : {len(task.history)} message(s)   artifacts: {[a.name for a in task.artifacts]}")


with running((make_app(agents.flights_card(url(1), streaming=True), agents.FlightsAgent()), port(1)),
             (make_app(agents.hotels_card(url(2), streaming=True), agents.HotelsAgent()), port(2))):
    asyncio.run(main())
