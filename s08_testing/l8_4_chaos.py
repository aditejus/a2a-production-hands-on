"""Lecture 8.4 - Chaos test the whole flow: break one agent at a time.

Run:  uv run s08_testing/l8_4_chaos.py
The planner depends on two agents. We break the hotels agent three ways (plus the healthy baseline) and assert the planner's
promise each time: it always answers, within 2 s, still with the flight, and says what is missing.
"""
import asyncio
import time

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import open_client, request
from a2alab.planner import PlannerAgent, planner_card
from a2alab.serve import port, running, url


class Crashing(agents.HotelsAgent):
    async def execute(self, context, event_queue):
        raise RuntimeError("database connection lost")


FAULTS = {"healthy": agents.HotelsAgent(), "slow (5 s)": agents.HotelsAgent(delay=5.0),
          "crashes": Crashing(), "down (no server)": None}


async def run_case(i, label, executor):
    hotels_url = url(40 + i)
    servers = [(make_app(planner_card(url(50 + i)), PlannerAgent(url(1), hotels_url, timeout=1.0)), port(50 + i))]
    if executor is not None:
        servers.append((make_app(agents.hotels_card(hotels_url), executor), port(40 + i)))
    with running(*servers):
        t0 = time.perf_counter()
        async with open_client(url(50 + i), timeout=10) as c:
            async for r in c.send_message(request("Berlin to Lisbon on 2027-03-12 for 3 nights")):
                text = "".join(p.text for p in r.task.artifacts[0].parts[:1])
        secs = time.perf_counter() - t0
    checks = {"answered": bool(text), "under 2 s": secs < 2.0, "has flight": "SK205" in text,
              "says what's missing": label == "healthy" or "partial" in text}
    return secs, text, checks


async def main():
    ok = 0
    for i, (label, ex) in enumerate(FAULTS.items()):
        try:
            secs, text, checks = await run_case(i, label, ex)
        except Exception as e:                       # the planner itself broke: that is a FAIL, not the end of the suite
            secs, text, checks = 0.0, f"no answer: {type(e).__name__}", {"answered": False}
        good = all(checks.values())
        ok += good
        print(f"{label:17} {'PASS' if good else 'FAIL'}  {secs:.2f} s  {text}")
        if not good:
            print("   failed checks:", [k for k, v in checks.items() if not v])
    print(f"\n{ok}/{len(FAULTS)} chaos cases passed")


with running((make_app(agents.flights_card(url(1)), agents.FlightsAgent()), port(1))):
    asyncio.run(main())
