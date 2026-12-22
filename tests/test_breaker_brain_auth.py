"""Rules the review found missing: one test call in half-open, model failures fall back, scopes can't be talked around."""
import asyncio
import importlib.util
from pathlib import Path

import httpx
import pytest

from a2alab import cardlint
from a2alab.breaker import Breaker, CircuitOpen

ROOT = Path(__file__).resolve().parents[1]


async def test_half_open_lets_exactly_one_call_through():
    now = [0.0]
    b = Breaker(threshold=1, cooldown=1.0, clock=lambda: now[0])

    async def bad():
        raise TimeoutError

    async def slow_ok():
        await asyncio.sleep(0.01)
        return "ok"
    with pytest.raises(TimeoutError):
        await b.call(bad)
    now[0] = 1.5
    res = await asyncio.gather(*[b.call(slow_ok) for _ in range(10)], return_exceptions=True)
    assert res.count("ok") == 1 and sum(isinstance(r, CircuitOpen) for r in res) == 9
    assert b.state == "closed"


def brain():
    spec = importlib.util.spec_from_file_location("brain", ROOT / "s05_frameworks" / "l5_4_llm_brain.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("reply, ok", [
    ('{"from": "Berlin", "to": "Lisbon", "day": "2027-03-12"}', True), ('{"from": "Berlin", "to": "Lisbon"}', True),
    ('{"from": "Berlin", "to": "Lisbon", "day": "12 March 2027"}', False), ('{"from": "Berlin", "to": "Lisboa"}', False),
    ("[1, 2]", False), ("Sure!", False), ('{"from": "Berlin", "to": "Lisbon", "day": "2023-05-15"}', False)])
def test_model_reply_check(reply, ok):
    m = brain()
    assert bool(m.read_model_reply(reply, m.TEXT)) == ok


async def test_model_server_error_falls_back(monkeypatch):
    m = brain()

    async def boom(*_):
        raise httpx.ConnectError("model not there")
    monkeypatch.setattr(m, "ask_model", boom)
    a = m.SmartFlights("http://x")
    assert (await a.think(m.TEXT))["to"] == "Lisbon" and "rules" in a.used


@pytest.mark.parametrize("url, ok", [("https://a.example", True), ("http://localhost:9100/", True),
                                     ("http://localhost.evil.com/", False), ("http://10.0.0.5/", False)])
def test_safe_url(url, ok):
    assert cardlint.safe_url(url) == ok


async def test_cancelled_calls_do_not_open_a_healthy_breaker():
    b = Breaker(threshold=3)

    async def cancelled():
        raise asyncio.CancelledError
    for _ in range(3):
        with pytest.raises(asyncio.CancelledError):
            await b.call(cancelled)
    assert b.state == "closed" and b.failures == 0


def test_port_mask_leaves_ids_alone():
    from tools_check import _mod
    line = "task 48bf8f9f-2cbc-400d-9123-6255a7a178cc at http://127.0.0.1:9123/"
    assert _mod.mask(line, 9100) == "task <id> at http://127.0.0.1:<port 23>/"
