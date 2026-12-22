"""Lecture 5.4 - Swap the brain, keep the protocol: rules or a local LLM behind the same A2A agent.

Run:  uv run s05_frameworks/l5_4_llm_brain.py
      uv run s05_frameworks/l5_4_llm_brain.py "Get me from Berlin to Lisbon next Friday"     your own sentence (needs Ollama)
The same agent runs with three brains that turn free text into {from, to, day}:
  rules   : plain Python
  model   : a local LLM through Ollama's HTTP API (model in OLLAMA_MODEL, default qwen2.5:1.5b). If Ollama is not
            running, a STAND-IN server answers on the same API with a prepared reply: it is not a model, it only
            proves the plumbing. Install Ollama and run this again to see the real one.
  broken  : a 'model' that rambles instead of answering in JSON; the agent notices and falls back to rules.
The A2A side (card, state, artifact) is identical every time: the caller cannot tell which brain answered.
"""
import asyncio
import json
import os
import sys
import time

import httpx
from a2a.helpers import get_data_parts, new_data_part, new_text_part
from a2a.server.agent_execution import AgentExecutor
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from a2alab import travel
from a2alab.agents import request_fields, start_task
from a2alab.app import make_app, make_card, skill
from a2alab.client import STATE, open_client, request
from a2alab.serve import port, running, url

OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:1.5b")
TEXT = "I'm in Berlin and need to get to Lisbon on 2027-03-12"


def ollama_up() -> bool:
    try:
        return httpx.get(OLLAMA + "/api/tags", timeout=1).status_code == 200
    except httpx.HTTPError:
        return False


async def ask_model(base: str, text: str) -> str:
    prompt = ("Extract the trip as JSON with keys from, to, day (YYYY-MM-DD or null). Cities: "
              f"{', '.join(travel.CITIES)}. Text: {text}")
    async with httpx.AsyncClient(timeout=120) as hc:
        r = await hc.post(base + "/api/generate", json={"model": MODEL, "prompt": prompt, "format": "json",
                                                        "stream": False, "options": {"temperature": 0}})
        r.raise_for_status()
    return r.json()["response"]


def read_model_reply(reply: str, text: str) -> dict | None:
    """A model's reply is untrusted too: valid JSON, two cities we know, and no date the user didn't write. Or None."""
    try:
        f = json.loads(reply)
    except json.JSONDecodeError:
        return None
    if not isinstance(f, dict) or f.get("from") not in travel.CITIES or f.get("to") not in travel.CITIES:
        return None
    day = f.get("day")
    if day is not None and not (isinstance(day, str) and travel.DATE.fullmatch(day)):
        return None                            # "12 March 2027" would silently find zero flights
    if day is not None and day not in text:
        return None                            # the right format, but the model made it up ("next Friday" -> 2023-05-15)
    return {"from": f["from"], "to": f["to"], "day": day}


class SmartFlights(AgentExecutor):
    def __init__(self, model_url: str | None, name="model"):
        self.model_url, self.name = model_url, name
        self.used = self.refused = None        # our own log: which brain answered, which reply we threw away

    async def think(self, text: str) -> dict:
        if self.model_url:
            reply = "(no reply)"
            try:
                reply = await ask_model(self.model_url, text)
                fields = read_model_reply(reply, text)
            except (httpx.HTTPError, KeyError, ValueError):    # model server down, slow, or model not installed
                fields = None
            if fields:
                self.used = self.name
                return fields
            self.used, self.refused = "rules, after a bad model reply", " ".join(reply.split())[:80]
        else:
            self.used = "rules"
        return travel.parse_trip(text)

    async def execute(self, context, event_queue):
        text, _ = request_fields(context)
        up = await start_task(context, event_queue)
        f = await self.think(text)                                        # <- the only line that knows the brain
        found = travel.search_flights(f["from"], f["to"], f["day"])
        await up.add_artifact([new_text_part(f"{len(found)} flights {f['from']} -> {f['to']}"),
                               new_data_part({"ids": [x["id"] for x in found]})], name="flights")
        await up.complete()

    async def cancel(self, context, event_queue):
        raise NotImplementedError


def stand_in(reply: str) -> Starlette:
    """Speaks Ollama's /api/generate, returns a prepared reply. NOT a model."""
    async def generate(_request):
        return JSONResponse({"response": reply})
    return Starlette(routes=[Route("/api/generate", generate, methods=["POST"])])


def smart_card(base):
    return make_card("Flights agent (smart)", "Understands free-text flight requests and finds flights.", base,
                     [skill("search_flights", "Search flights", "Free text in, flights out.", ["travel", "flights"],
                            [TEXT])])


async def main(brains, text):
    seen = []
    print("request:", text, "\n")
    for label, agent, base in brains:
        start = time.perf_counter()
        async with open_client(base, timeout=120) as c:
            async for r in c.send_message(request(text)):
                art = r.task.artifacts[0]
                view = (STATE[r.task.status.state], art.name, art.parts[0].text, tuple(get_data_parts(art.parts)[0]["ids"]))
        seen.append(view)
        print(f"{label:7} caller sees: {view[0]}, artifact '{view[1]}', {view[2]}, {list(view[3])}")
        print(f"~       inside     : {agent.used} ({time.perf_counter() - start:.2f} s)")
        if agent.refused:
            print(f"~       refused    : {agent.refused}")
    print("\nsame answer for the caller every time:", len(set(seen)) == 1)


if __name__ == "__main__":
    real, text = ollama_up(), " ".join(sys.argv[1:]) or TEXT
    if text != TEXT and not real:
        sys.exit("Your own sentence needs a real model: start Ollama first. The stand-in has only one prepared reply.")
    # '~' = depends on your machine
    print("~ model brain:", f"Ollama {MODEL}" if real else "Ollama not running -> stand-in server (prepared reply, not a model)")
    model_url = OLLAMA if real else url(20)
    brains = [("rules", SmartFlights(None), url(1)), ("model", SmartFlights(model_url, f"Ollama {MODEL}" if real else "stand-in reply, not a model"), url(2)),
              ("broken", SmartFlights(url(21)), url(3))]
    with running((stand_in('{"from": "Berlin", "to": "Lisbon", "day": "2027-03-12"}'), port(20)),
                 (stand_in("Sure! I would love to help you plan a trip."), port(21)),
                 *[(make_app(smart_card(b), a), port(i)) for i, (_, a, b) in enumerate(brains, 1)]):
        asyncio.run(main(brains, text))
