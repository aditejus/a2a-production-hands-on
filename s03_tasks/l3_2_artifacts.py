"""Lecture 3.2 - Artifacts: results another program can read.

Run:  uv run s03_tasks/l3_2_artifacts.py
A task's result is an ARTIFACT: named, with parts. The text part is for people; the data part (JSON) is
for programs. We read the data part, find the cheapest hotel, and add the flight to get a trip price.
Watch out: JSON numbers in a data part come back as floats (118 -> 118.0). Convert before you print money.
"""
import asyncio

from a2a.helpers import get_data_parts, get_text_parts

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import open_client, request
from a2alab.serve import port, running, url


async def main():
    async with open_client(url(2)) as c:
        async for r in c.send_message(request(data={"city": "Lisbon", "nights": 3, "max_per_night": 100})):
            task = r.task
    art = task.artifacts[0]
    print(f"artifact '{art.name}' id={art.artifact_id} with {len(art.parts)} parts")
    print("  text part :", get_text_parts(art.parts)[0])
    hotels = get_data_parts(art.parts)[0]["hotels"]
    print("  data part :", len(hotels), "hotels, first one raw ->", {k: hotels[0][k] for k in ("name", "per_night", "total")})
    cheapest = min(hotels, key=lambda h: h["total"])

    async with open_client(url(1)) as c:
        async for r in c.send_message(request(data={"from": "Berlin", "to": "Lisbon", "day": "2027-03-12"})):
            flights = get_data_parts(r.message.parts)[0]["flights"]
    flight = flights[0]
    total = int(flight["price"]) + int(cheapest["total"])
    print(f"\ncheapest hotel : {cheapest['name']}  3 nights = ${int(cheapest['total'])}")
    print(f"cheapest flight: {flight['id']} = ${int(flight['price'])}")
    print(f"trip total     : ${total}   (computed from data parts, not by reading the sentences)")


with running((make_app(agents.flights_card(url(1)), agents.FlightsAgent()), port(1)),
             (make_app(agents.hotels_card(url(2)), agents.HotelsAgent()), port(2))):
    asyncio.run(main())
