"""Lecture 6.2 - An MCP gateway to your A2A agents (so Claude Code, Cursor & co. can use them).

Run:  uv run s06_mcp/l6_2_mcp_gateway.py
Many AI apps speak MCP, not A2A. The gateway is an MCP server with two tools:
  list_agents()            -> reads every agent card (names, skills)
  ask_agent(agent, text)   -> sends an A2A message and returns the text + data
Here an MCP client (the same one an AI app uses) calls the gateway in-process.
To plug it into an MCP host, run the gateway alone:  uv run s06_mcp/l6_2_mcp_gateway.py --serve
"""
import asyncio
import json
import sys

import httpx
from a2a.client import A2ACardResolver
from a2a.helpers import get_data_parts, get_text_parts
from mcp import Client
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import open_client, request
from a2alab.serve import port, running, url

AGENTS = {"flights": url(1), "hotels": url(2), "booking": url(3)}
gateway = MCPServer("a2a-gateway")


@gateway.tool(structured_output=True)
async def list_agents() -> dict:
    """List the A2A agents behind this gateway, with their skills."""
    out = {}
    async with httpx.AsyncClient() as hc:
        for name, base in AGENTS.items():
            card = await A2ACardResolver(hc, base).get_agent_card()
            out[name] = {"title": card.name, "skills": [s.id for s in card.skills]}
    return out


@gateway.tool(structured_output=True)
async def ask_agent(agent: str, text: str) -> dict:
    """Send a request to one A2A agent (see list_agents) and return its answer."""
    if agent not in AGENTS:
        raise ToolError(f"unknown agent '{agent}', known: {sorted(AGENTS)}")
    async with open_client(AGENTS[agent]) as c:
        async for r in c.send_message(request(text)):
            if r.HasField("message"):
                parts = r.message.parts
            else:           # a finished task has an artifact; a paused or rejected one only has a status message
                parts = r.task.artifacts[0].parts if r.task.artifacts else r.task.status.message.parts
    data = get_data_parts(parts)
    return {"text": " ".join(get_text_parts(parts)), "items": len(next(iter(data[0].values()))) if data else 0}


async def demo():
    async with Client(gateway) as mcp:
        print("MCP tools:", [t.name for t in (await mcp.list_tools()).tools])
        r = await mcp.call_tool("list_agents", {})
        print("list_agents ->", json.dumps(r.structured_content))
        for agent, text in [("flights", "Berlin to Lisbon on 2027-03-12"), ("hotels", "Hotels in Tokyo for 4 nights"),
                            ("booking", "Book SK205"), ("trains", "Paris to Rome")]:
            r = await mcp.call_tool("ask_agent", {"agent": agent, "text": text})
            shown = r.structured_content if not r.is_error else "ERROR " + r.content[0].text
            print(f"ask_agent({agent!r}) -> {shown}")


with running((make_app(agents.flights_card(url(1)), agents.FlightsAgent()), port(1)),
             (make_app(agents.hotels_card(url(2)), agents.HotelsAgent()), port(2)),
             (make_app(agents.booking_card(url(3)), agents.BookingAgent()), port(3))):
    if "--serve" in sys.argv:
        gateway.run()          # stdio MCP server for a host app; agents run inside this process
    else:
        asyncio.run(demo())
