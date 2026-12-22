"""Lecture 5.2 - One agent, two bindings: JSON-RPC and REST (HTTP+JSON).

Run:  uv run s05_frameworks/l5_2_bindings.py
The card lists both doors. A client says which it prefers; the same agent answers the same way.
"""
import asyncio

import httpx

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import describe, open_client, request
from a2alab.serve import port, running, url


async def main():
    card = httpx.get(url(2) + "/.well-known/agent-card.json").json()
    print("card offers:", [(i["protocolBinding"], i["url"]) for i in card["supportedInterfaces"]])
    for binding in ["JSONRPC", "HTTP+JSON"]:
        async with open_client(url(2), bindings=[binding]) as c:
            async for r in c.send_message(request("Hotels in Lisbon for 3 nights")):
                print(f"{binding:9} client ({type(c._transport).__name__}): {describe(r)}")
    print("\nThe REST door is plain HTTP paths:")
    r = httpx.post(url(2) + "/rest/message:send", json={"message": {"role": "ROLE_USER", "messageId": "m-rest-1",
                   "parts": [{"text": "Hotels in Tokyo for 2 nights"}]}}, headers={"A2A-Version": "1.0"})
    t = r.json()["task"]
    print(f"  POST /rest/message:send -> HTTP {r.status_code}, state {t['status']['state']}, "
          f"'{t['artifacts'][0]['parts'][0]['text']}'")
    r = httpx.get(url(2) + f"/rest/tasks/{t['id']}", headers={"A2A-Version": "1.0"})
    print(f"  GET  /rest/tasks/<id>   -> HTTP {r.status_code}, state {r.json()['status']['state']}")


with running((make_app(agents.hotels_card(url(2), rest=True), agents.HotelsAgent(), rest=True), port(2))):
    asyncio.run(main())
