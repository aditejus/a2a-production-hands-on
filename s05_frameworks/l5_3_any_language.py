"""Lecture 5.3 - Any language can call an A2A agent: curl, no Python client.

Run:  uv run s05_frameworks/l5_3_any_language.py
We run real curl commands (installed on Windows 10+, macOS and Linux) against a live agent. If your
machine has no curl, the script says so and sends the same bytes with Python instead.
"""
import json
import shutil
import subprocess

import httpx

from a2alab import agents
from a2alab.app import make_app
from a2alab.serve import port, running, url

BASE = url(1)
BODY = json.dumps({"jsonrpc": "2.0", "id": "c1", "method": "SendMessage", "params": {"message": {
    "role": "ROLE_USER", "messageId": "curl-1", "parts": [{"data": {"from": "Berlin", "to": "Lisbon",
                                                                    "max_price": 130}}]}}})


def call(args, method="GET", body=None):
    if shutil.which("curl"):
        cmd = ["curl", "-s", "-X", method, "-H", "Content-Type: application/json", "-H", "A2A-Version: 1.0"]
        cmd += (["-d", body] if body else []) + [args]
        print("$ " + " ".join(c if " " not in c and "{" not in c else f"'{c}'" for c in cmd)[:150])
        return json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    print("(no curl on this machine: sending the same request with Python)")
    return httpx.request(method, args, content=body, headers={"Content-Type": "application/json",
                                                              "A2A-Version": "1.0"}).json()


with running((make_app(agents.flights_card(BASE), agents.FlightsAgent()), port(1))):
    card = call(BASE + "/.well-known/agent-card.json")
    print("  ->", card["name"], "/", card["skills"][0]["id"])
    out = call(BASE + "/", "POST", BODY)
    parts = out["result"]["message"]["parts"]
    print("  ->", parts[0]["text"])
    print("  -> flight ids in the data part:", [f["id"] for f in parts[1]["data"]["flights"]])
