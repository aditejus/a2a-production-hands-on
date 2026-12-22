"""Lecture 7.5 - Trace one request across three agents (OpenTelemetry).

Run:  uv run s07_production/l7_5_tracing.py
One user request -> planner agent -> flights agent + hotels agent. The A2A SDK's OpenTelemetry plugin
creates a span for every A2A call on both sides and passes the trace id along in the HTTP headers, so all
spans join ONE trace. Here spans are kept in memory and printed as a tree; in production you send them
to Jaeger, Grafana Tempo, Langfuse or any OTLP backend.
"""
import asyncio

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

from a2alab import agents  # noqa: E402
from a2alab.app import make_app  # noqa: E402
from a2alab.client import open_client, request  # noqa: E402
from a2alab.planner import PlannerAgent, planner_card  # noqa: E402
from a2alab.serve import port, running, url  # noqa: E402

async def main():
    tracer = trace.get_tracer("course")
    with tracer.start_as_current_span("user request: plan my trip"):
        async with open_client(url(5)) as c:
            async for r in c.send_message(request("Berlin to Lisbon on 2027-03-12 for 3 nights")):
                print("answer:", "".join(p.text for p in r.task.artifacts[0].parts[:1]))
    spans = sorted(exporter.get_finished_spans(), key=lambda s: s.start_time)
    by_id = {s.context.span_id: s for s in spans}
    print(f"\n{len(spans)} spans, {len({s.context.trace_id for s in spans})} trace id: {spans[0].context.trace_id:032x}")

    def depth(s):
        d = 0
        while s.parent and s.parent.span_id in by_id:
            s, d = by_id[s.parent.span_id], d + 1
        return d

    for s in spans:
        a = s.attributes
        where = a.get("gen_ai.agent.name", "")
        ms = (s.end_time - s.start_time) / 1e6
        begin = (s.start_time - spans[0].start_time) / 1e6
        # '~' = live line: flights and hotels run in parallel, so their order can swap between runs
        print(f"  ~ {'  ' * depth(s)}{s.kind.name.lower():8} {s.name:12} {where:16} {ms:7.1f} ms  (starts at {begin:.0f} ms)")
    count = {}
    for s in spans:
        key = f"{s.kind.name.lower()}:{s.attributes.get('gen_ai.agent.name', 'app')}"
        count[key] = count.get(key, 0) + 1
    print("spans by side and agent:", dict(sorted(count.items())))
    keys = sorted({k for s in spans for k in s.attributes if k.startswith(("a2a", "gen_ai", "rpc"))})
    print("\nattributes you can search on:", ", ".join(keys[:10]))


with running((make_app(agents.flights_card(url(1)), agents.FlightsAgent()), port(1)),
             (make_app(agents.hotels_card(url(2)), agents.HotelsAgent()), port(2)),
             (make_app(planner_card(url(5)), PlannerAgent(url(1), url(2))), port(5))):
    asyncio.run(main())
