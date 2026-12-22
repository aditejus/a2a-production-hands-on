"""Lecture 3.3 - Multi-turn tasks: the agent asks, you answer, same task.

Run:  uv run s03_tasks/l3_3_multi_turn.py
The booking agent pauses in 'input-required' when something is missing. You reply in the SAME task by
sending its task_id and context_id. Forget them and the agent starts a brand-new task.
"""
import asyncio

from a2a.helpers import get_data_parts

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import STATE, open_client, parts_text, request
from a2alab.serve import port, running, url


async def turn(c, text, task_id=None, context_id=None):
    async for r in c.send_message(request(text, task_id=task_id, context_id=context_id)):
        t = r.task
    note = parts_text(t.status.message.parts) if t.HasField("status") and t.status.HasField("message") else ""
    print(f"  you  : {text}")
    print(f"  agent: [{STATE[t.status.state]}] {note}".rstrip())
    return t


async def main():
    async with open_client(url(3)) as c:
        print("Conversation 1, done right (task id passed back each time):")
        t = await turn(c, "I want to book a seat")
        first_id = t.id
        t = await turn(c, "SK205", t.id, t.context_id)
        t = await turn(c, "name: Maria Silva", t.id, t.context_id)
        if t.artifacts:
            print("  booking artifact:", dict(sorted(get_data_parts(t.artifacts[0].parts)[0].items())))
        print("  same task all along?", t.id == first_id, "| messages in history:", len(t.history))

        print("\nConversation 2, the classic bug (task id forgotten on the reply):")
        t1 = await turn(c, "Book SK205")
        t2 = await turn(c, "name: Ken Ito")
        print("  same task?", t1.id == t2.id, "-> the agent never saw the name with the flight")


with running((make_app(agents.booking_card(url(3)), agents.BookingAgent()), port(3))):
    asyncio.run(main())
