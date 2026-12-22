"""Lecture 2.1 - Write an agent card that gets picked.

Run:  uv run s02_cards/l2_1_card.py
The card is the agent's public business card at /.well-known/agent-card.json: who it is, where to call it,
what it can do (skills, with examples), what formats it speaks, and how to authenticate.
"""
import asyncio
import json

import httpx
from a2a.client import A2ACardResolver
from a2a.types import AgentProvider

from a2alab import agents, auth
from a2alab.app import make_app, make_card, skill
from a2alab.serve import port, running, url

BASE = url(2)
card = make_card(
    "Hotels agent",
    "Finds hotel options in Lisbon and Tokyo for a number of nights, best rated first, with prices in USD.",
    BASE,
    [skill("search_hotels", "Search hotels",
           "Hotels in a city for N nights, optional max price per night. Send text or "
           "{city, nights, max_per_night}. Returns a text summary and a JSON list.",
           ["travel", "hotels", "lodging"],
           ["Hotels in Lisbon for 3 nights", '{"city": "Tokyo", "nights": 4, "max_per_night": 100}'])],
    version="1.2.0", provider=AgentProvider(organization="Example Travel Co", url="https://example.com"),
    documentation_url="https://example.com/agents/hotels", **auth.security_fields())


async def main():
    async with httpx.AsyncClient() as hc:
        fetched = await A2ACardResolver(hc, BASE).get_agent_card()
        raw = (await hc.get(BASE + "/.well-known/agent-card.json")).json()
    print("Fetched with A2ACardResolver from", BASE + "/.well-known/agent-card.json")
    print(f"  name        : {fetched.name}  (version {fetched.version})")
    print(f"  description : {fetched.description}")
    print(f"  provider    : {fetched.provider.organization}")
    print(f"  call me at  : {[(i.protocol_binding, i.url) for i in fetched.supported_interfaces]}")
    print(f"  streaming   : {fetched.capabilities.streaming}   push: {fetched.capabilities.push_notifications}")
    print(f"  input modes : {list(fetched.default_input_modes)}  output: {list(fetched.default_output_modes)}")
    print(f"  auth        : {sorted(fetched.security_schemes)}")
    for s in fetched.skills:
        print(f"  skill       : {s.id} tags={list(s.tags)}")
        for e in s.examples:
            print(f"     example  : {e}")
    print(f"The card is {len(json.dumps(raw))} characters of JSON with {len(raw)} top-level fields:")
    print("  " + ", ".join(sorted(raw)))


with running((make_app(card, agents.HotelsAgent()), port(2))):
    asyncio.run(main())
