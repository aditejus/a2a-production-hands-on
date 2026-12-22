"""Lecture 8.3 - Project 3: an interoperability suite (every agent x every way of calling it).

Run:  uv run s08_testing/l8_3_interop_suite.py
Partners will call your agents with different clients. The suite runs the same 4 checks through
4 callers: the SDK over JSON-RPC, the SDK over REST, raw JSON-RPC (any language) and raw REST (curl-style).
Point AGENTS at your own agents to certify them.
"""
import asyncio

import httpx
from a2a.types import GetTaskRequest

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import open_client, request
from a2alab.serve import port, running, url

AGENTS = {"hotels": (url(2), "Hotels in Lisbon for 2 nights"), "report": (url(4), "Report: Berlin to Lisbon"),
          "booking": (url(3), "Book SK205")}
H = {"A2A-Version": "1.0"}
MSG = lambda text: {"role": "ROLE_USER", "messageId": "interop-1", "parts": [{"text": text}]}


async def sdk(base, text, binding):
    async with open_client(base, bindings=[binding]) as c:
        async for r in c.send_message(request(text)):
            task = r.task
        again = await c.get_task(GetTaskRequest(id=task.id))
        try:
            await c.get_task(GetTaskRequest(id="missing"))
            nf = False
        except Exception as e:
            nf = "not found" in str(e).lower()
    return {"send": bool(task.id), "get": again.id == task.id, "not_found": nf}


async def raw_rpc(base, text):
    async with httpx.AsyncClient(headers=H) as hc:
        t = (await hc.post(base + "/", json={"jsonrpc": "2.0", "id": 1, "method": "SendMessage",
                                             "params": {"message": MSG(text)}})).json()["result"]["task"]
        g = (await hc.post(base + "/", json={"jsonrpc": "2.0", "id": 2, "method": "GetTask",
                                             "params": {"id": t["id"]}})).json()["result"]
        e = (await hc.post(base + "/", json={"jsonrpc": "2.0", "id": 3, "method": "GetTask",
                                             "params": {"id": "missing"}})).json()["error"]
    return {"send": bool(t["id"]), "get": g["id"] == t["id"], "not_found": e["code"] == -32001}


async def raw_rest(base, text):
    async with httpx.AsyncClient(headers=H) as hc:
        t = (await hc.post(base + "/rest/message:send", json={"message": MSG(text)})).json()["task"]
        g = (await hc.get(base + f"/rest/tasks/{t['id']}")).json()
        e = await hc.get(base + "/rest/tasks/missing")
    return {"send": bool(t["id"]), "get": g["id"] == t["id"], "not_found": e.status_code == 404}


async def main():
    callers = {"sdk-jsonrpc": lambda b, t: sdk(b, t, "JSONRPC"), "sdk-rest": lambda b, t: sdk(b, t, "HTTP+JSON"),
               "raw-jsonrpc": raw_rpc, "raw-rest": raw_rest}
    total = passed = 0
    print(f"{'agent':8} {'caller':12} card send get not-found")
    for name, (base, text) in AGENTS.items():
        card_ok = httpx.get(base + "/.well-known/agent-card.json").status_code == 200
        for cname, fn in callers.items():
            try:
                res = {"card": card_ok, **await fn(base, text)}
            except Exception as e:
                res = {"card": card_ok, "send": False, "get": False, "not_found": False, "err": type(e).__name__}
            marks = ["PASS" if res[k] else "FAIL" for k in ("card", "send", "get", "not_found")]
            total += 4
            passed += marks.count("PASS")
            print(f"{name:8} {cname:12} {' '.join(marks)}" + (f"  ({res['err']})" if "err" in res else ""))
    print(f"\n{passed}/{total} checks passed")


with running((make_app(agents.hotels_card(url(2), rest=True), agents.HotelsAgent(), rest=True), port(2)),
             (make_app(agents.booking_card(url(3), rest=True), agents.BookingAgent(), rest=True), port(3)),
             (make_app(agents.report_card(url(4), rest=True, streaming=False), agents.ReportAgent(0.0), rest=True),
              port(4))):
    asyncio.run(main())
