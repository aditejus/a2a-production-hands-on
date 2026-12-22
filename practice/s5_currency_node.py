"""Practice 5 (after section 5): add a node to the LangGraph graph.   Check:  uv run practice/check.py 5
The graph turns a USD total into a verdict. Add a 'currency' node BEFORE 'verdict' that sets total_eur
(USD x 0.92, rounded to cents): 441 USD -> 405.72 EUR. The A2A side does not change at all."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class Trip(TypedDict, total=False):
    total_usd: float
    total_eur: float
    verdict: str


def verdict(s: Trip) -> Trip:
    return {"verdict": f"Total ${s['total_usd']:g}" + (f" = {s['total_eur']} EUR" if "total_eur" in s else "")}


def build_graph():
    g = StateGraph(Trip)
    g.add_node("verdict", verdict)
    g.add_edge(START, "verdict")
    g.add_edge("verdict", END)
    return g.compile()
