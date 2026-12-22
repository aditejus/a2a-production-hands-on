"""Lecture 8.1: unit tests for agents, in-process (no ports, no network, runs in well under a second)."""
from conftest import send

from a2alab import agents, travel
from a2alab.app import make_app

H = {"A2A-Version": "1.0"}


def test_parse_trip_reads_all_fields():
    t = travel.parse_trip("Berlin to Lisbon on 2027-03-12 for 3 nights, budget 600")
    assert t == {"from": "Berlin", "to": "Lisbon", "day": "2027-03-12", "nights": 3, "budget": 600}


def test_sold_out_flight_is_never_offered():
    assert "SK309" not in [f["id"] for f in travel.search_flights("Berlin", "Lisbon", "2027-03-12")]


async def test_flights_agent_answers_with_message(asgi):
    app = make_app(agents.flights_card("http://agent"), agents.FlightsAgent())
    async with asgi(app) as c:
        r = (await c.post("/", json=send("Berlin to Lisbon on 2027-03-12"), headers=H)).json()
    parts = r["result"]["message"]["parts"]
    assert parts[0]["text"].startswith("2 flights")
    assert [f["id"] for f in parts[1]["data"]["flights"]] == ["SK205", "SK101"]


async def test_hotels_agent_rejects_unknown_city(asgi):
    app = make_app(agents.hotels_card("http://agent"), agents.HotelsAgent())
    async with asgi(app) as c:
        r = (await c.post("/", json=send("Hotels in Atlantis"), headers=H)).json()
    assert r["result"]["task"]["status"]["state"] == "TASK_STATE_REJECTED"


async def test_booking_needs_name_then_completes(asgi):
    app = make_app(agents.booking_card("http://agent"), agents.BookingAgent())
    async with asgi(app) as c:
        t = (await c.post("/", json=send("Book SK205"), headers=H)).json()["result"]["task"]
        assert t["status"]["state"] == "TASK_STATE_INPUT_REQUIRED"
        t = (await c.post("/", json=send("name: Ana Lima", task_id=t["id"], context_id=t["contextId"]),
                          headers=H)).json()["result"]["task"]
    assert t["status"]["state"] == "TASK_STATE_COMPLETED"
    assert t["artifacts"][0]["parts"][1]["data"]["booking"] == "BK-SK205-AL"
