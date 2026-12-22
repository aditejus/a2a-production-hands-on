from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class Trip(TypedDict, total=False):
    total_usd: float
    total_eur: float
    verdict: str


def verdict(s: Trip) -> Trip:
    return {"verdict": f"Total ${s['total_usd']:g}" + (f" = {s['total_eur']} EUR" if "total_eur" in s else "")}


def currency(s: Trip) -> Trip:
    return {"total_eur": round(s["total_usd"] * 0.92, 2)}


def build_graph():
    g = StateGraph(Trip)
    g.add_node("currency", currency)
    g.add_node("verdict", verdict)
    g.add_edge(START, "currency")
    g.add_edge("currency", "verdict")
    g.add_edge("verdict", END)
    return g.compile()
