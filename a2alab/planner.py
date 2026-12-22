"""A planner agent that calls other agents over A2A (used by tracing, chaos and the capstone)."""
from __future__ import annotations

import asyncio

from a2a.helpers import get_data_parts, new_data_part, new_text_part
from a2a.server.agent_execution import AgentExecutor

from a2alab import travel
from a2alab.agents import request_fields, start_task
from a2alab.app import make_card, skill
from a2alab.client import open_client, request


async def ask(base: str, data: dict, timeout=3.0, headers=None) -> dict:
    """Send a data request to an agent; return the first data part of its message or artifact."""
    async with open_client(base, timeout=timeout, headers=headers) as c:
        async for r in c.send_message(request(data=data)):
            parts = r.message.parts if r.HasField("message") else (
                r.task.artifacts[0].parts if r.task.artifacts else [])
    d = get_data_parts(parts)
    return d[0] if d else {}


class PlannerAgent(AgentExecutor):
    """Asks flights + hotels agents in PARALLEL, checks the replies, writes a plan. Degrades if one fails."""

    def __init__(self, flights_url: str, hotels_url: str, timeout=3.0, headers=None):
        self.flights_url, self.hotels_url, self.timeout, self.headers = flights_url, hotels_url, timeout, headers

    async def execute(self, context, event_queue):
        text, data = request_fields(context)
        up = await start_task(context, event_queue)
        t = {**travel.parse_trip(text), **{k: v for k, v in data.items() if v is not None}}
        nights = int(t.get("nights") or 3)
        f_req = {"from": t["from"], "to": t["to"], "day": t["day"]}
        h_req = {"city": t["to"], "nights": nights}
        flights, hotels = await asyncio.gather(ask(self.flights_url, f_req, self.timeout, self.headers),
                                               ask(self.hotels_url, h_req, self.timeout, self.headers),
                                               return_exceptions=True)
        notes, plan = [], {}
        fl = check_list(flights, "flights", {"id": str, "price": (int, float)})
        ho = check_list(hotels, "hotels", {"name": str, "total": (int, float)})
        if isinstance(fl, str):
            notes.append("flights: " + fl)
        elif not fl:
            notes.append("flights: none found")
        else:
            plan["flight"] = {"id": fl[0]["id"], "price": int(fl[0]["price"])}
        if isinstance(ho, str):
            notes.append("hotels: " + ho)
        elif not ho:
            notes.append("hotels: none found")
        else:
            cheapest = min(ho, key=lambda h: h["total"])
            plan["hotel"] = {"name": cheapest["name"], "total": int(cheapest["total"])}
        plan["total"] = sum(v.get("price", v.get("total", 0)) for v in plan.values() if isinstance(v, dict))
        plan["complete"] = not notes
        summary = (f"flight {plan['flight']['id']} " if "flight" in plan else "no flight ") + \
                  (f"+ {plan['hotel']['name']} " if "hotel" in plan else "+ no hotel ") + f"= ${plan['total']}"
        await up.add_artifact([new_text_part(summary + ("" if not notes else " (partial: " + "; ".join(notes) + ")")),
                               new_data_part(plan)], name="plan")
        await up.complete()

    async def cancel(self, context, event_queue):
        raise NotImplementedError


MAX_ITEMS, MAX_TEXT = 50, 40      # a hotel name longer than 40 characters is not a hotel name


def check_list(reply, key, fields: dict):
    """Validate another agent's reply before trusting it. Returns a list, or a string saying what is wrong."""
    if isinstance(reply, BaseException):
        return f"agent failed ({type(reply).__name__})"
    items = reply.get(key) if isinstance(reply, dict) else None
    if not isinstance(items, list):
        return f"reply has no '{key}' list"
    if len(items) > MAX_ITEMS:
        return f"reply too large ({len(items)} items)"
    for it in items:
        if not isinstance(it, dict):
            return "item is not an object"
        for name, typ in fields.items():
            value = it.get(name)
            if not isinstance(value, typ) or isinstance(value, bool):
                return f"item field '{name}' missing or wrong type"
            if isinstance(value, str) and len(value) > MAX_TEXT:
                return f"item field '{name}' too long ({len(value)} characters)"
            if isinstance(value, (int, float)) and not (0 < value < 20000):
                return f"item field '{name}' out of range ({value:g})"
    return items


def planner_card(base_url: str, **kw):
    return make_card("Trip planner", "Plans a trip by asking the flights and hotels agents, cheapest options.",
                     base_url, [skill("plan_trip", "Plan a trip", "Cheapest flight + cheapest hotel with a total.",
                                      ["travel", "planner"], ["Berlin to Lisbon on 2027-03-12 for 3 nights"])], **kw)
