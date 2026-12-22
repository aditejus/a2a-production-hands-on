"""Lecture 2.3 - Lint your agent card before you ship it.

Run:  uv run s02_cards/l2_3_card_lint.py
Two live agents: a rushed one and the finished hotels agent. We fetch each card over HTTP and run the
course linter (a2alab/cardlint.py) on the JSON. Errors break callers; warnings make you hard to find.
"""
import httpx

from a2alab import agents, auth, cardlint
from a2alab.app import make_app, make_card, skill
from a2alab.serve import port, running, url

rushed = make_card("hotels", "hotels", url(5),
                   [skill("h", "h", "hotels", [], []), skill("h", "h2", "more hotels", ["x"], [])], version="v2")
finished = agents.hotels_card(url(2), version="1.2.0", **auth.security_fields())

with running((make_app(rushed, agents.HotelsAgent()), port(5)), (make_app(finished, agents.HotelsAgent()), port(2))):
    for name, base in [("rushed card", url(5)), ("finished card", url(2))]:
        card = httpx.get(base + "/.well-known/agent-card.json").json()
        findings = cardlint.lint(card)
        print(f"\n{name}  ({base})  score {cardlint.score(findings)}/100")
        for level, msg in findings:
            print(f"  {level:5}  {msg}")
        if not findings:
            print("  no findings")
