"""Project 2 - A secured, traced MCP gateway to your A2A agents (reference solution).

Run:  uv run projects/project2_gateway.py
Build it yourself first from sections 6 and 7:
  1) two agents that refuse callers without a token                      (lecture 7.4)
  2) an MCP gateway that holds the token, so the AI app never sees it    (lecture 6.2)
  3) one trace per question, from the MCP tool call to the agent         (lecture 7.5)
  4) every agent behind the gateway scores 10/10 in the readiness check  (lecture 9.3)
"""
import asyncio
import importlib.util
import logging
from pathlib import Path

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from a2a import plugins
from a2a.plugins.otel import OpenTelemetryPlugin

exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
trace.set_tracer_provider(provider)
plugins.set_global(plugins.sequential(OpenTelemetryPlugin()))      # before any client/handler is built

from a2a.helpers import get_text_parts  # noqa: E402
from mcp import Client  # noqa: E402
from mcp.server import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from a2alab import agents, auth  # noqa: E402
from a2alab.app import make_app  # noqa: E402
from a2alab.client import open_client, request  # noqa: E402
from a2alab.serve import port, running, url  # noqa: E402

AGENTS = {"flights": url(1), "hotels": url(2)}
TOKEN = {"Authorization": "Bearer viewer-token-456"}               # read-only: the gateway cannot book or refund
tracer = trace.get_tracer("gateway")
gateway = MCPServer("a2a-gateway-secured")


@gateway.tool(structured_output=True)
async def ask_agent(agent: str, text: str) -> dict:
    """Send a request to one A2A agent and return its answer."""
    if agent not in AGENTS:
        raise ToolError(f"unknown agent '{agent}', known: {sorted(AGENTS)}")
    with tracer.start_as_current_span("mcp tool: ask_agent"):
        async with open_client(AGENTS[agent], headers=TOKEN) as c:
            async for r in c.send_message(request(text)):
                parts = r.message.parts if r.HasField("message") else (
                    r.task.artifacts[0].parts if r.task.artifacts else r.task.status.message.parts)
    return {"text": " ".join(get_text_parts(parts))}


async def main():
    async with Client(gateway) as mcp:
        for agent, text in [("flights", "Berlin to Lisbon on 2027-03-12"), ("hotels", "Hotels in Lisbon for 3 nights")]:
            exporter.clear()
            r = await mcp.call_tool("ask_agent", {"agent": agent, "text": text})
            spans = [s for s in exporter.get_finished_spans()
                     if s.name.startswith("mcp tool") or s.attributes.get("a2a.method.name") == "SendMessage"]
            print(f"{agent:8} -> {r.structured_content['text']}")
            print(f"         {len(spans)} spans, {len({s.context.trace_id for s in spans})} trace: gateway tool, client call, agent")
        print("token visible in the MCP answer:", "viewer-token" in str(r.structured_content))
    try:
        async with open_client(AGENTS["flights"]) as c:
            async for r in c.send_message(request("Berlin to Lisbon")):
                print("around the gateway, no token: answered (this should not happen)")
    except Exception as e:
        print("around the gateway, no token: refused,", "HTTP 401" if "401" in str(e) else type(e).__name__)


def ready_rows(base, text):
    f = Path(__file__).resolve().parents[1] / "s09_capstone" / "l9_3_ready_check.py"
    spec = importlib.util.spec_from_file_location("ready", f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.check(base, token="viewer-token-456", text=text)


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)          # the readiness check sends broken requests on purpose
    SEC = auth.security_fields()
    with running((make_app(agents.flights_card(url(1), **SEC), agents.FlightsAgent(), middleware=auth.MIDDLEWARE), port(1)),
                 (make_app(agents.hotels_card(url(2), **SEC), agents.HotelsAgent(), middleware=auth.MIDDLEWARE), port(2))):
        asyncio.run(main())
        for name, text in [("flights", "Berlin to Lisbon"), ("hotels", "Hotels in Lisbon for 2 nights")]:
            rows = ready_rows(AGENTS[name], text)
            print(f"readiness {name:8} {sum(ok for _, ok, _ in rows)}/{len(rows)}")
