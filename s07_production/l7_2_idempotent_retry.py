"""Lecture 7.2 - Retries without double bookings (idempotency + backoff with jitter).

Run:  uv run s07_production/l7_2_idempotent_retry.py
The booking agent is slow on its first answer: it BOOKS the seat, then the reply arrives after the
caller's 1 s time limit. The caller retries. Two callers:
  naive : a new message id on every retry       -> the agent books twice
  safe  : the SAME message id on every retry,   -> the agent sees the repeat and returns the first booking
          and the agent remembers ids it has done
Waits between tries grow (0.2 s, 0.4 s, ...) with a little random 'jitter' so 100 callers don't retry
at the same instant.
"""
import asyncio
import random
import uuid

from a2a.helpers import new_data_part, new_text_part
from a2a.server.agent_execution import AgentExecutor

from a2alab.agents import request_fields, start_task
from a2alab.app import make_app, make_card, skill
from a2alab.client import open_client, request
from a2alab.serve import port, running, url


class SlowFirstBooking(AgentExecutor):
    def __init__(self, dedupe: bool, slow_calls: int = 1):
        self.slow_calls = slow_calls
        self.dedupe, self.bookings, self.done, self.calls = dedupe, [], {}, 0

    async def execute(self, context, event_queue):
        text, _ = request_fields(context)
        up = await start_task(context, event_queue)
        mid = context.message.message_id                  # with logins, use (caller name, message id) as the key
        self.calls += 1
        if self.dedupe and mid in self.done:
            ref = self.done[mid]                          # seen this request before: same answer, no new booking
        else:
            ref = f"BK-{len(self.bookings) + 1:03d}"
            self.bookings.append(ref)
            self.done[mid] = ref
        if self.calls <= self.slow_calls:
            await asyncio.sleep(1.5)                      # the reply is late (network hiccup, overloaded agent)
        await up.add_artifact([new_text_part(f"booked {ref}"), new_data_part({"booking": ref})], name="booking")
        await up.complete()

    async def cancel(self, context, event_queue):
        raise NotImplementedError


async def book_with_retries(base, same_id: bool, rng, tries=4):
    mid = str(uuid.uuid4())
    for attempt in range(1, tries + 1):
        if not same_id:
            mid = str(uuid.uuid4())
        try:
            async with open_client(base, timeout=1.0) as c:
                async for r in c.send_message(request("Book SK205 for Maria Silva", message_id=mid)):
                    ref = "".join(p.text for p in r.task.artifacts[0].parts[:1])
            print(f"   try {attempt}: {ref}")
            return
        except Exception as e:  # timeouts arrive as the SDK's A2AClientTimeoutError
            wait = 0.2 * 2 ** (attempt - 1) * (1 + rng.uniform(-0.25, 0.25))
            print(f"   try {attempt}: no answer in 1 s ({type(e).__name__}); wait {wait:.2f} s and retry")
            await asyncio.sleep(wait)


async def main():
    rng = random.Random(7)
    for label, same_id, agent, p in [("naive caller (new id per try)", False, naive, 1),
                                     ("safe caller (same id) + agent that remembers ids", True, safe, 2)]:
        print(label)
        await book_with_retries(url(p), same_id, rng)
        await asyncio.sleep(1.0)
        print(f"   => agent made {len(agent.bookings)} booking(s): {agent.bookings}\n")


card = lambda p: make_card("Booking agent", "Books flights for travellers, one seat per request.", url(p),
                           [skill("book", "Book", "Book a flight.", ["booking"], ["Book SK205"])])
naive, safe = SlowFirstBooking(dedupe=False), SlowFirstBooking(dedupe=True)
with running((make_app(card(1), naive), port(1)), (make_app(card(2), safe), port(2))):
    asyncio.run(main())
