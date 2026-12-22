"""Lecture 8.2: contract tests. Every agent we ship must keep these promises to its callers."""
import pytest
from conftest import rpc, send

from a2alab import agents, auth, cardlint
from a2alab.app import make_app

H = {"A2A-Version": "1.0"}
ALL = [("flights", agents.flights_card, agents.FlightsAgent, "Berlin to Lisbon"),
       ("hotels", agents.hotels_card, agents.HotelsAgent, "Hotels in Lisbon for 2 nights"),
       ("booking", agents.booking_card, agents.BookingAgent, "Book SK205"),
       ("report", agents.report_card, lambda: agents.ReportAgent(0.0), "Report: Berlin to Lisbon")]


@pytest.fixture(params=ALL, ids=[a[0] for a in ALL])
def agent(request):
    name, card_fn, ex, text = request.param
    card = card_fn("http://127.0.0.1:9100", **auth.security_fields())
    return card, make_app(card, ex()), text


async def test_card_is_served_and_lint_clean(agent, asgi):
    card, app, _ = agent
    async with asgi(app) as c:
        raw = (await c.get("/.well-known/agent-card.json")).json()
    assert raw["name"] == card.name
    assert [l for l, _ in cardlint.lint(raw) if l == "error"] == []


async def test_reply_is_message_or_task_with_text(agent, asgi):
    _, app, text = agent
    async with asgi(app) as c:
        res = (await c.post("/", json=send(text), headers=H)).json()["result"]
    assert set(res) <= {"message", "task"}
    parts = res["message"]["parts"] if "message" in res else (
        res["task"]["artifacts"][0]["parts"] if res["task"].get("artifacts") else res["task"]["status"]["message"]["parts"])
    assert any(p.get("text", "").strip() for p in parts)


async def test_unknown_task_gives_task_not_found(agent, asgi):
    _, app, _ = agent
    async with asgi(app) as c:
        err = (await c.post("/", json=rpc("GetTask", {"id": "nope"}), headers=H)).json()["error"]
    assert err["code"] == -32001
