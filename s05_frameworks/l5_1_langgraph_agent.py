"""Lecture 5.1 - Wrap a LangGraph graph as an A2A agent.

Run:  uv run s05_frameworks/l5_1_langgraph_agent.py
Inside: a LangGraph StateGraph (parse -> price -> verdict) that checks a trip against a budget.
Outside: a normal A2A agent. The caller never learns which framework is inside; it only sees the card,
the task and the artifact. Each graph node's update is forwarded as an A2A status update.
"""
import asyncio
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from a2a.helpers import new_data_part, new_text_part
from a2a.server.agent_execution import AgentExecutor
from a2a.types import TaskState

from a2alab import travel
from a2alab.agents import request_fields, start_task
from a2alab.app import make_app, make_card, skill
from a2alab.client import describe, open_client, request
from a2alab.serve import port, running, url


class Trip(TypedDict, total=False):
    text: str
    fields: dict
    cost: dict
    verdict: str


def parse(s: Trip) -> Trip:
    return {"fields": travel.parse_trip(s["text"])}


def price(s: Trip) -> Trip:
    f = s["fields"]
    out = travel.search_flights(f["from"], f["to"], f["day"])[0]
    back = travel.search_flights(f["to"], f["from"])[0]
    hotel = min(travel.search_hotels(f["to"], f["nights"] or 1), key=lambda h: h["total"])
    return {"cost": {"flight_out": out["price"], "flight_back": back["price"], "hotel": hotel["total"],
                     "hotel_name": hotel["name"], "total": out["price"] + back["price"] + hotel["total"]}}


def verdict(s: Trip) -> Trip:
    budget, total = s["fields"]["budget"], s["cost"]["total"]
    if budget is None:
        return {"verdict": f"Total ${total}. No budget given."}
    gap = budget - total
    return {"verdict": f"Total ${total}: " + (f"fits, ${gap} left" if gap >= 0 else f"over budget by ${-gap}")}


g = StateGraph(Trip)
g.add_node("parse", parse)
g.add_node("price", price)
g.add_node("verdict", verdict)
g.add_edge(START, "parse")
g.add_edge("parse", "price")
g.add_edge("price", "verdict")
g.add_edge("verdict", END)
GRAPH = g.compile()


class LangGraphAgent(AgentExecutor):
    """The adapter: A2A request in -> graph.astream -> A2A events out."""

    async def execute(self, context, event_queue):
        text, _ = request_fields(context)
        up = await start_task(context, event_queue)
        final: Trip = {"text": text}
        async for update in GRAPH.astream({"text": text}, stream_mode="updates"):
            node, values = next(iter(update.items()))
            final.update(values)
            await up.update_status(TaskState.TASK_STATE_WORKING,
                                   up.new_agent_message([new_text_part(f"langgraph node '{node}' done")]))
        await up.add_artifact([new_text_part(final["verdict"]), new_data_part(final["cost"])], name="budget-check")
        await up.complete()

    async def cancel(self, context, event_queue):
        raise NotImplementedError


card = make_card("Budget checker", "Prices a trip (flights out and back + cheapest hotel) and checks it "
                 "against a budget.", url(6),
                 [skill("budget_check", "Budget check", "Total trip cost vs. a budget, with the parts.",
                        ["travel", "budget"], ["Berlin to Lisbon on 2027-03-12 for 3 nights, budget 600"])],
                 streaming=True)


async def main():
    print("graph nodes:", [n for n in GRAPH.get_graph().nodes if not n.startswith("__")])
    for text in ["Berlin to Lisbon on 2027-03-12 for 3 nights, budget 600",
                 "Toronto to Tokyo on 2027-04-02 for 7 nights, budget 2000"]:
        print(f"\nrequest: {text}")
        async with open_client(url(6), streaming=True) as c:
            async for r in c.send_message(request(text)):
                print("  " + describe(r))


with running((make_app(card, LangGraphAgent()), port(6))):
    asyncio.run(main())
