"""The course agents (AgentExecutors). Each one is small and rule-based, so runs are fast and repeatable.

FlightsAgent   quick lookups -> answers with a single Message (no task)
HotelsAgent    returns a Task with an artifact (the hotel list as text + JSON)
BookingAgent   multi-turn: asks for what is missing (input-required), then books
ReportAgent    a long job: streams progress + artifact chunks, can be cancelled
"""
from __future__ import annotations

import asyncio

from a2a.helpers import get_data_parts, new_data_part, new_message, new_task, new_text_part
from a2a.server.agent_execution import AgentExecutor
from a2a.server.tasks import TaskUpdater
from a2a.types import Role, TaskState

from a2alab import travel
from a2alab.app import make_card, skill
from a2alab.auth import scopes_of


def request_fields(context) -> tuple[str, dict]:
    """The user's text and the first data part (if any) of the incoming message."""
    msg = context.message
    data = get_data_parts(msg.parts) if msg else []
    return context.get_user_input(), (data[0] if data and isinstance(data[0], dict) else {})


async def start_task(context, event_queue) -> TaskUpdater:
    """Open a task (state 'submitted') unless this message continues one, then mark it 'working'."""
    if context.current_task is None:
        await event_queue.enqueue_event(new_task(context.task_id, context.context_id,
                                                 TaskState.TASK_STATE_SUBMITTED, history=[context.message]))
    up = TaskUpdater(event_queue, context.task_id, context.context_id)
    await up.start_work()
    return up


def agent_msg(text: str, data=None, context=None):
    parts = [new_text_part(text)] + ([new_data_part(data)] if data is not None else [])
    return new_message(parts, context_id=context.context_id if context else None,
                       task_id=context.task_id if context else None, role=Role.ROLE_AGENT)


# ---------------------------------------------------------------- flights: quick answer, Message only
class FlightsAgent(AgentExecutor):
    async def execute(self, context, event_queue):
        text, data = request_fields(context)
        trip = travel.parse_trip(text)
        origin, dest = data.get("from") or trip["from"], data.get("to") or trip["to"]
        day = data.get("day") or trip["day"]
        max_price = data.get("max_price")
        if not origin or not dest:
            await event_queue.enqueue_event(new_message([new_text_part(
                "Please name two cities, for example: Berlin to Lisbon on 2027-03-12.")],
                context_id=context.context_id))
            return
        found = travel.search_flights(origin, dest, day, int(max_price) if max_price else None)
        line = (f"{len(found)} flights {origin} -> {dest}" + (f" on {day}" if day else "") +
                (f", cheapest {found[0]['id']} at ${found[0]['price']}" if found else ""))
        await event_queue.enqueue_event(new_message(
            [new_text_part(line), new_data_part({"flights": found})], context_id=context.context_id))

    async def cancel(self, context, event_queue):
        raise NotImplementedError


def flights_card(base_url: str, **kw):
    return make_card("Flights agent", "Finds flights between two cities on a day, cheapest first.", base_url,
                     [skill("search_flights", "Search flights",
                            "Flights between two cities, optional day and max price. Send text or "
                            "{from, to, day, max_price}.",
                            ["travel", "flights"], ["Berlin to Lisbon on 2027-03-12"])], **kw)


# ---------------------------------------------------------------- hotels: task + artifact
class HotelsAgent(AgentExecutor):
    def __init__(self, delay: float = 0.0):
        self.delay = delay

    async def execute(self, context, event_queue):
        text, data = request_fields(context)
        up = await start_task(context, event_queue)
        if self.delay:
            await asyncio.sleep(self.delay)
        trip = travel.parse_trip(text)
        city = data.get("city") or trip["to"] or trip["from"]
        nights = int(data.get("nights") or trip["nights"] or 1)
        cap = data.get("max_per_night")
        if not city:
            await up.reject(up.new_agent_message([new_text_part("I only know Lisbon and Tokyo hotels.")]))
            return
        hotels = travel.search_hotels(city, nights, int(cap) if cap else None)
        await up.add_artifact([new_text_part(f"{len(hotels)} hotels in {city} for {nights} nights"),
                               new_data_part({"hotels": hotels})], name="hotel-options")
        await up.complete()

    async def cancel(self, context, event_queue):
        up = TaskUpdater(event_queue, context.task_id, context.context_id)
        await up.cancel()


def hotels_card(base_url: str, **kw):
    return make_card("Hotels agent", "Hotel options in a city for a number of nights, best rated first.", base_url,
                     [skill("search_hotels", "Search hotels", "Hotels in a city for N nights, optional max price "
                            "per night. Send text or {city, nights, max_per_night}.",
                            ["travel", "hotels"], ["Hotels in Lisbon for 3 nights"])], **kw)


# ---------------------------------------------------------------- booking: multi-turn (input-required)
class BookingAgent(AgentExecutor):
    """Books a flight. If the traveller's name is missing, the task pauses in input-required.
    With need_scope set, only callers that hold that scope can book."""

    def __init__(self, need_scope: str | None = None):
        self.need_scope = need_scope

    async def execute(self, context, event_queue):
        text, data = request_fields(context)
        task = context.current_task
        up = await start_task(context, event_queue)
        # this agent only does one thing, so check first: never ask a stranger for a name
        if self.need_scope and self.need_scope not in scopes_of(context):
            await up.reject(up.new_agent_message([new_text_part(f"You lack scope {self.need_scope}.")]))
            return
        # remember fields across turns: earlier user messages live in the task history
        fields: dict = {}
        history = list(task.history) if task else []
        for m in history + ([context.message] if context.message else []):
            if m.role != Role.ROLE_USER:
                continue
            for d in get_data_parts(m.parts):
                if isinstance(d, dict):
                    fields.update(d)
            t = " ".join(p.text for p in m.parts if p.text)
            for f in travel.FLIGHTS:
                if f["id"] in t:
                    fields["flight"] = f["id"]
            if "name" not in fields and t.lower().startswith("name:"):
                fields["name"] = t.split(":", 1)[1].strip()
        if "flight" not in fields:
            await up.requires_input(up.new_agent_message([new_text_part("Which flight? Send a flight id like SK205.")]))
            return
        if "name" not in fields:
            await up.requires_input(up.new_agent_message([new_text_part(
                f"Flight {fields['flight']} has seats. What is the traveller's full name? Reply 'name: ...'")]))
            return
        ref = "BK-" + fields["flight"] + "-" + "".join(w[0] for w in fields["name"].split()).upper()
        await up.add_artifact([new_text_part(f"Booked {fields['flight']} for {fields['name']}"),
                               new_data_part({"booking": ref, "flight": fields["flight"], "name": fields["name"]})],
                              name="booking")
        await up.complete()

    async def cancel(self, context, event_queue):
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel()


def booking_card(base_url: str, **kw):
    return make_card("Booking agent", "Books a seat on a flight. Asks for anything missing.", base_url,
                     [skill("book_flight", "Book a flight", "Book a flight id for a traveller. "
                            "Asks for the name if it is missing.", ["travel", "booking"],
                            ["Book SK205", "name: Maria Silva"])], **kw)


# ---------------------------------------------------------------- report: long, streaming, cancellable
class ReportAgent(AgentExecutor):
    STEPS = ["Reading the trip", "Checking flights", "Checking hotels", "Adding costs", "Writing the summary"]

    def __init__(self, step_seconds: float = 0.4):
        self.step_seconds = step_seconds

    async def execute(self, context, event_queue):
        text, data = request_fields(context)
        up = await start_task(context, event_queue)
        trip = travel.parse_trip(text)
        trip.update({k: v for k, v in data.items() if v is not None})
        origin, dest = trip["from"] or "Berlin", trip["to"] or "Lisbon"
        nights = int(trip["nights"] or 3)
        flights = travel.search_flights(origin, dest, trip["day"])
        back = travel.search_flights(dest, origin)
        hotels = travel.search_hotels(dest, nights)
        for i, step in enumerate(self.STEPS, 1):
            await up.update_status(TaskState.TASK_STATE_WORKING,
                                   up.new_agent_message([new_text_part(f"step {i}/{len(self.STEPS)}: {step}")]))
            await asyncio.sleep(self.step_seconds)
            if i == 2:
                await up.add_artifact([new_text_part(f"Out: {flights[0]['id']} ${flights[0]['price']}. ")],
                                      artifact_id="report", name="trip-report", append=False, last_chunk=False)
            if i == 3:
                await up.add_artifact([new_text_part(f"Hotel: {hotels[0]['name']} ${hotels[0]['total']}. ")],
                                      artifact_id="report", name="trip-report", append=True, last_chunk=False)
        total = flights[0]["price"] + back[0]["price"] + hotels[0]["total"]
        await up.add_artifact([new_text_part(f"Back: {back[0]['id']} ${back[0]['price']}. Total ${total}.")],
                              artifact_id="report", name="trip-report", append=True, last_chunk=True)
        await up.complete()

    async def cancel(self, context, event_queue):
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel(
            new_message([new_text_part("Cancelled by the caller.")], role=Role.ROLE_AGENT))


def report_card(base_url: str, **kw):
    kw.setdefault("streaming", True)
    return make_card("Trip report agent", "Builds a priced trip report step by step and streams progress.",
                     base_url, [skill("trip_report", "Trip report", "Flights out and back plus the best hotel, "
                                      "with a total. Streams each step.", ["travel", "report"],
                                      ["Report: Berlin to Lisbon on 2027-03-12 for 3 nights"])], **kw)
