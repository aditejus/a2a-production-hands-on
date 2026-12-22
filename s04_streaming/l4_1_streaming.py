"""Lecture 4.1 - Streaming: see progress while the agent works (Server-Sent Events).

Run:  uv run s04_streaming/l4_1_streaming.py
The same 5-step report job, asked twice. Blocking: you wait in silence until it is done. Streaming
(SendStreamingMessage over SSE): every status change and artifact chunk arrives the moment it happens.
"""
import asyncio
import time

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import describe, open_client, request
from a2alab.serve import port, running, url

TRIP = "Report: Berlin to Lisbon on 2027-03-12 for 3 nights"


async def main():
    async with open_client(url(4), streaming=False) as c:
        t0 = time.perf_counter()
        async for r in c.send_message(request(TRIP)):
            first = time.perf_counter() - t0
            print(f"BLOCKING : nothing for {first:.2f} s, then one answer: {describe(r)}")

    print("\nSTREAMING:")
    async with open_client(url(4), streaming=True) as c:
        t0, times, n, chunks = time.perf_counter(), [], 0, []
        async for r in c.send_message(request(TRIP)):
            times.append(time.perf_counter() - t0)
            n += 1
            print(f"  [{times[-1]:.2f} s] {describe(r)}")
            if r.HasField("artifact_update"):
                chunks.append("".join(p.text for p in r.artifact_update.artifact.parts))
    print(f"\nstreaming: first update after {times[0]:.2f} s, {n} events, done after {times[-1]:.2f} s")
    print(f"blocking : first byte after {first:.2f} s")
    print("report rebuilt from 3 appended chunks:", "".join(chunks))


with running((make_app(agents.report_card(url(4), streaming=True), agents.ReportAgent(0.4)), port(4))):
    asyncio.run(main())
