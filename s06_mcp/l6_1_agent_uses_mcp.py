"""Lecture 6.1 - A2A between agents, MCP for tools: both in one flow.

Run:  uv run s06_mcp/l6_1_agent_uses_mcp.py
The caller talks A2A to a 'quote agent'. The quote agent prices the trip, then calls an MCP TOOL server
(fx_mcp_server.py, over stdio) to convert the total into the traveller's currency.
  agent <-> agent : A2A  (tasks, negotiation, long jobs, opaque partners)
  agent  -> tool  : MCP  (a function with a schema, owned by you)
"""
import asyncio
import sys
from pathlib import Path

from a2a.helpers import new_data_part, new_text_part
from a2a.server.agent_execution import AgentExecutor
from mcp import Client, StdioServerParameters

from a2alab import travel
from a2alab.agents import request_fields, start_task
from a2alab.app import make_app, make_card, skill
from a2alab.client import describe, open_client, request
from a2alab.serve import port, running, url

FX = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).with_name("fx_mcp_server.py"))])


class QuoteAgent(AgentExecutor):
    async def execute(self, context, event_queue):
        text, data = request_fields(context)
        up = await start_task(context, event_queue)
        t = travel.parse_trip(text)
        out = travel.search_flights(t["from"], t["to"], t["day"])[0]
        back = travel.search_flights(t["to"], t["from"])[0]
        hotel = min(travel.search_hotels(t["to"], t["nights"]), key=lambda h: h["total"])
        usd = out["price"] + back["price"] + hotel["total"]
        async with Client(FX) as mcp:                       # MCP: list tools, call one
            tools = [tl.name for tl in (await mcp.list_tools()).tools]
            res = await mcp.call_tool("convert", {"amount": usd, "to_currency": data.get("currency", "EUR")})
        fx = res.structured_content
        await up.add_artifact([new_text_part(f"Trip ${usd} = {fx['amount']} {fx['currency']} "
                                             f"(MCP tools seen: {tools})"),
                               new_data_part({"usd": usd, **fx})], name="quote")
        await up.complete()

    async def cancel(self, context, event_queue):
        raise NotImplementedError


card = make_card("Quote agent", "Prices a trip and quotes it in the traveller's currency.", url(7),
                 [skill("quote", "Trip quote", "Trip total in USD and in a currency you choose.",
                        ["travel", "quote", "currency"], ["Berlin to Lisbon on 2027-03-12 for 3 nights"])])

with running((make_app(card, QuoteAgent()), port(7))):
    async def main():
        for cur in ["EUR", "JPY"]:
            async with open_client(url(7)) as c:
                async for r in c.send_message(request("Berlin to Lisbon on 2027-03-12 for 3 nights",
                                                      data={"currency": cur})):
                    print(describe(r))
                    print("  quote:", "".join(p.text for p in r.task.artifacts[0].parts[:1]))
    asyncio.run(main())
