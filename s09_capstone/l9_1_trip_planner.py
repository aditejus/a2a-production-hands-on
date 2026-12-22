"""Lecture 9.1 - Project 1: the travel planner, end to end (five agents, everything from the course).

Run:  uv run s09_capstone/l9_1_trip_planner.py
  discovery by skill -> secured calls (bearer token) -> planner fans out in parallel -> streamed report
  -> multi-turn booking -> one summary table.
Change TRIP below and run again.
"""
import asyncio
import time

import httpx
from a2a.client import A2ACardResolver
from a2a.helpers import get_data_parts

from a2alab import agents, auth
from a2alab.app import make_app
from a2alab.client import STATE, open_client, parts_text, request
from a2alab.planner import PlannerAgent, planner_card
from a2alab.serve import port, running, url

TRIP = "Berlin to Lisbon on 2027-03-12 for 3 nights"
APP = {"Authorization": "Bearer app-token-321"}           # this program
PLANNER = {"Authorization": "Bearer planner-token-123"}   # the planner agent, when it calls its partners
VIEWER = {"Authorization": "Bearer viewer-token-456"}     # a real caller that may only read
SEC = auth.security_fields()
REGISTRY = [url(1), url(2), url(3), url(4), url(5)]
NEED = {"plan": "planner", "report": "report", "book": "booking"}


async def main():
    t_all = time.perf_counter()
    rows = []
    async with httpx.AsyncClient() as hc:
        cards = {b: await A2ACardResolver(hc, b).get_agent_card() for b in REGISTRY}
    find = {need: next(b for b, c in cards.items() if any(tag in s.tags for s in c.skills for tag in [want]))
            for need, want in NEED.items()}
    print("1) discovered", len(cards), "agents; picked by skill tag:",
          {k: cards[v].name for k, v in find.items()})
    rows.append(("discover", f"{len(cards)} cards read", "-"))

    t0 = time.perf_counter()
    async with open_client(find["plan"], headers=APP) as c:
        async for r in c.send_message(request(TRIP)):
            plan_text = parts_text(r.task.artifacts[0].parts[:1])
            plan = get_data_parts(r.task.artifacts[0].parts)[0]
    print("2) planner (asks flights + hotels in parallel):", plan_text)
    rows.append(("plan", plan_text, f"{time.perf_counter() - t0:.2f} s"))

    t0, n = time.perf_counter(), 0
    async with open_client(find["report"], headers=APP, streaming=True) as c:
        async for r in c.send_message(request("Report: " + TRIP)):
            n += 1
            if r.HasField("status_update") and r.status_update.status.HasField("message"):
                print("   stream:", parts_text(r.status_update.status.message.parts))
            if r.HasField("artifact_update") and r.artifact_update.last_chunk:
                last = parts_text(r.artifact_update.artifact.parts)
    print(f"3) streamed report: {n} events, ends with '{last}'")
    rows.append(("report", f"{n} streamed events", f"{time.perf_counter() - t0:.2f} s"))

    flight = plan["flight"]["id"]                          # from the data part, never from the sentence
    t0 = time.perf_counter()
    async with open_client(find["book"], headers=APP) as c:
        tid = cid = None
        for text in [f"Book {flight}", "name: Maria Silva"]:
            async for r in c.send_message(request(text, task_id=tid, context_id=cid)):
                t = r.task
            tid, cid = t.id, t.context_id
            print(f"4) booking: you '{text}' -> {STATE[t.status.state]}")
    booking = parts_text(t.artifacts[0].parts[:1])
    rows.append(("book", booking, f"{time.perf_counter() - t0:.2f} s"))

    async with httpx.AsyncClient() as hc:
        r = await hc.post(find["book"] + "/", json={"jsonrpc": "2.0", "id": 1, "method": "GetTask",
                                                    "params": {"id": tid}})
    print(f"5) same call without a token -> HTTP {r.status_code} (every agent is secured)")
    async with open_client(find["book"], headers=VIEWER) as c:
        async for r2 in c.send_message(request(f"Book {flight}")):
            t = r2.task
    print(f"6) a read-only caller tries to book -> {STATE[t.status.state]}: {parts_text(t.status.message.parts)}")
    rows.append(("security", f"no token -> HTTP {r.status_code}, read-only -> {STATE[t.status.state]}", "-"))

    print(f"\n{'step':9} {'result':55} time")
    for step, res, secs in rows:
        print(f"{step:9} {res:55} {secs}")
    print(f"total {time.perf_counter() - t_all:.2f} s")


MW = auth.MIDDLEWARE
with running((make_app(agents.flights_card(url(1), **SEC), agents.FlightsAgent(), middleware=MW), port(1)),
             (make_app(agents.hotels_card(url(2), **SEC), agents.HotelsAgent(), middleware=MW), port(2)),
             (make_app(agents.booking_card(url(3), **SEC), agents.BookingAgent(need_scope="travel:book"), middleware=MW), port(3)),
             (make_app(agents.report_card(url(4), **SEC), agents.ReportAgent(0.2), middleware=MW), port(4)),
             (make_app(planner_card(url(5), **SEC), PlannerAgent(url(1), url(2), headers=PLANNER), middleware=MW),
              port(5))):
    asyncio.run(main())
