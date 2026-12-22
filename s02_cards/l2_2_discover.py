"""Lecture 2.2 - Find the right agent by its skills (discovery).

Run:  uv run s02_cards/l2_2_discover.py
Four agents run. The router only knows their URLs. It reads each card, scores every skill against the
request (words shared with the skill's tags, name and examples), and sends the request to the best one.
"""
import asyncio
import re

import httpx
from a2a.client import A2ACardResolver

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import describe, open_client, request
from a2alab.serve import port, running, url

REGISTRY = [url(1), url(2), url(3), url(4)]          # all the router knows: four addresses
REQUESTS = ["Find flights Berlin to Lisbon on 2027-03-12",
            "Need hotels in Tokyo for 4 nights",
            "Book flight SK205",
            "Make a trip report: Berlin to Lisbon on 2027-03-12 for 3 nights"]


def words(text):
    return set(re.findall(r"[a-z]+", text.lower())) - {"a", "to", "on", "for", "in", "the"}


def best_skill(cards, text):
    scored = []
    for base, card in cards.items():
        for s in card.skills:
            vocab = words(" ".join(list(s.tags) + [s.name, s.id.replace("_", " ")] + list(s.examples)))
            # "flights" and "flight" should match: compare word stems of 5 letters
            hits = {w for w in words(text) if any(w[:5] == v[:5] for v in vocab)}
            scored.append((len(hits), base, card.name, s.id, sorted(hits)))
    return sorted(scored, key=lambda x: -x[0])[0]


async def main():
    async with httpx.AsyncClient() as hc:
        cards = {b: await A2ACardResolver(hc, b).get_agent_card() for b in REGISTRY}
    print(f"Read {len(cards)} cards:", ", ".join(c.name for c in cards.values()))
    for text in REQUESTS:
        score, base, name, sid, hits = best_skill(cards, text)
        print(f"\nrequest : {text}\nroute to: {name} / {sid}  (score {score}, matched {hits})")
        async with open_client(base) as c:
            async for r in c.send_message(request(text)):
                print("  " + describe(r)[:110])


with running((make_app(agents.flights_card(url(1)), agents.FlightsAgent()), port(1)),
             (make_app(agents.hotels_card(url(2)), agents.HotelsAgent()), port(2)),
             (make_app(agents.booking_card(url(3)), agents.BookingAgent()), port(3)),
             (make_app(agents.report_card(url(4), streaming=False), agents.ReportAgent(0.0)), port(4))):
    asyncio.run(main())
