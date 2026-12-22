"""Lecture 1.2 - A2A on the wire: the raw HTTP behind one agent call (no SDK on the client side).

Run:  uv run s01_start/l1_2_wire.py
What you see: 1) GET the agent card  2) POST one JSON-RPC 'SendMessage'  3) the JSON answer.
"""
import json

import httpx

from a2alab import agents
from a2alab.app import make_app
from a2alab.serve import port, running, url

BASE = url(1)


def show(title, obj, keep=40):
    text = json.dumps(obj, indent=2)
    lines = text.splitlines()
    print(f"--- {title} ({len(lines)} lines)")
    print("\n".join(lines[:keep]) + ("\n  ..." if len(lines) > keep else ""))


with running((make_app(agents.flights_card(BASE), agents.FlightsAgent()), port(1))):
    card = httpx.get(BASE + "/.well-known/agent-card.json").json()
    print("1) GET /.well-known/agent-card.json ->", card["name"], "| skills:", [s["id"] for s in card["skills"]])
    print("   talks:", [(i["protocolBinding"], i["url"]) for i in card["supportedInterfaces"]])

    body = {"jsonrpc": "2.0", "id": 1, "method": "SendMessage",
            "params": {"message": {"role": "ROLE_USER", "messageId": "msg-001",
                                   "parts": [{"text": "Berlin to Lisbon on 2027-03-12"}]}}}
    show("2) POST / (JSON-RPC request)", body)
    r = httpx.post(BASE + "/", json=body, headers={"A2A-Version": "1.0"})
    print(f"   HTTP {r.status_code}, {len(r.content)} bytes")
    answer = r.json()
    msg = answer["result"]["message"]
    if len(msg["parts"]) > 1:
        answer["result"]["message"]["parts"][1]["data"]["flights"] = f"<{len(msg['parts'][1]['data']['flights'])} flights>"
    show("3) JSON-RPC response (flight list shortened)", answer)
    print("The answer is a message from role", msg["role"], "with", len(msg["parts"]), "parts: text + data." if len(msg["parts"]) > 1 else "part: only text, so no flights to read.")
