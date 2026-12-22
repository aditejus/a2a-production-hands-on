"""Lecture 9.2 - Agent payments in plain words: the AP2 mandate idea, simulated.

Run:  uv run s09_capstone/l9_2_ap2_concepts.py
AP2 (Agent Payments Protocol, announced by Google in September 2025, usable as an A2A extension) answers: when an
AGENT pays, how does the shop know the human really agreed? With signed 'mandates'. Names from specification v0.2:
  open mandate     : the limits the human allows while away ("a Lisbon trip, max $400, until 2027-03-01")
  checkout mandate : the exact cart, items + total (closed: nothing left to decide).
                     Older articles use "intent" and "cart" mandate for a similar pair
  payment mandate  : for the payment side, tied to that checkout by a hash
This is a CONCEPT SIMULATION with an HMAC signature from Python's standard library, not the AP2 SDK and
not real money. Real AP2 uses public-key signatures by the user, the agent
and the merchant; here one shared key stands in for all of them.
"""
import hashlib
import hmac
import json

USER_KEY = b"demo-key-held-by-the-user-device"     # in real life: a private key on the user's device


def sign(doc: dict) -> dict:
    body = json.dumps(doc, sort_keys=True).encode()
    return {"doc": doc, "sig": hmac.new(USER_KEY, body, hashlib.sha256).hexdigest()[:16]}


def verify(signed: dict) -> bool:
    body = json.dumps(signed["doc"], sort_keys=True).encode()
    return hmac.compare_digest(signed["sig"], hmac.new(USER_KEY, body, hashlib.sha256).hexdigest()[:16])


def merchant_accepts(limits, checkout) -> str:
    if not verify(limits):
        return "REFUSE: open mandate: signature invalid"
    if not verify(checkout):
        return "REFUSE: checkout mandate: signature invalid (changed after the user approved it)"
    if checkout["doc"]["total"] > limits["doc"]["max_total"]:
        return f"REFUSE: checkout ${checkout['doc']['total']} is over the user's limit ${limits['doc']['max_total']}"
    payment = {"checkout_hash": hashlib.sha256(json.dumps(checkout["doc"], sort_keys=True).encode()).hexdigest()[:12],
               "amount": checkout["doc"]["total"]}
    return f"ACCEPT: payment mandate {payment}"


limits = sign({"type": "open mandate", "task": "Lisbon trip", "max_total": 400, "expires": "2027-03-01"})
print("open mandate, signed by the user :", limits["doc"], "sig", limits["sig"])
cart = sign({"type": "checkout mandate", "items": [["SK205", 118], ["Harbour View Rooms x3", 192]], "total": 310})
print("checkout mandate, user approved  :", cart["doc"]["items"], "total", cart["doc"]["total"])

print("\n1) honest agent pays for the approved cart")
print("   ", merchant_accepts(limits, cart))

print("2) a compromised agent swaps the hotel for a pricier one after approval")
tampered = {"doc": {**cart["doc"], "items": [["SK205", 118], ["Avenida Grand x3", 630]], "total": 748},
            "sig": cart["sig"]}
print("   ", merchant_accepts(limits, tampered))

print("3) the agent builds a new, properly signed cart, but it breaks the user's limit")
big = sign({"type": "checkout mandate", "items": [["SK101", 142], ["Avenida Grand x3", 630]], "total": 772})
print("   ", merchant_accepts(limits, big))
