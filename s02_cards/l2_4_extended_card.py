"""Lecture 2.4 - Public card vs extended card: show more to callers you trust.

Run:  uv run s02_cards/l2_4_extended_card.py
The public card (no login) lists only the safe skill. After authenticating, a caller can ask for the
EXTENDED card (JSON-RPC method GetExtendedAgentCard). We tailor it to the caller's scopes: only callers
with 'travel:refund' see the refund skill.
"""
import asyncio

import httpx
from a2a.types import GetExtendedAgentCardRequest

from a2alab import agents, auth
from a2alab.app import make_app, skill
from a2alab.client import open_client
from a2alab.serve import port, running, url

BASE = url(3)
REFUND = skill("refund_booking", "Refund a booking", "Refunds a booking reference in full. Staff only: "
               "needs the travel:refund scope.", ["travel", "refund", "staff"], ["Refund BK-SK205-MS"])

public = agents.booking_card(BASE, extended=True, **auth.security_fields())
extended = agents.booking_card(BASE, extended=True, **auth.security_fields())
extended.skills.append(REFUND)


async def tailor(card, ctx):
    """Called for every extended-card request: drop staff skills for callers without the refund scope."""
    scopes = set(ctx.state["auth"].scopes) if "auth" in ctx.state else set()
    if "travel:refund" not in scopes:
        keep = [s for s in card.skills if s.id != "refund_booking"]
        del card.skills[:]
        card.skills.extend(keep)
    return card


app = make_app(public, agents.BookingAgent(), extended_card=extended, middleware=auth.MIDDLEWARE)
app.state.handler.extended_card_modifier = tailor


async def main():
    pub = httpx.get(BASE + "/.well-known/agent-card.json").json()
    print("public card (anyone)       :", [s["id"] for s in pub["skills"]],
          "| extendedAgentCard =", pub["capabilities"].get("extendedAgentCard"))
    r = httpx.post(BASE + "/", json={"jsonrpc": "2.0", "id": 1, "method": "GetExtendedAgentCard", "params": {}})
    print("extended, no token         : HTTP", r.status_code, r.json())
    for who, token in [("viewer-token-456", "viewer-token-456"), ("admin-token-789", "admin-token-789")]:
        async with open_client(BASE, headers={"Authorization": f"Bearer {token}"}) as c:
            card = await c.get_extended_agent_card(GetExtendedAgentCardRequest())
        name, scopes = auth.KEYS[token]
        print(f"extended, {name:16} : {[s.id for s in card.skills]}   scopes={sorted(scopes)}")


with running((app, port(3))):
    asyncio.run(main())
