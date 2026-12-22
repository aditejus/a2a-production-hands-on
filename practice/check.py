"""Check your practice tasks.

    uv run practice/check.py 3              check your practice/s3_*.py
    uv run practice/check.py 3 --solution   check our solution instead
    uv run practice/check.py --all          all nine

Exit code 0 when every check passes.
"""
from __future__ import annotations

import asyncio
import importlib.util
import logging
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
logging.disable(logging.CRITICAL)            # checks send broken requests on purpose; keep the output short

import httpx  # noqa: E402
from a2a.helpers import get_data_parts  # noqa: E402

from a2alab import agents, cardlint  # noqa: E402
from a2alab.app import make_app  # noqa: E402
from a2alab.client import STATE, open_client, request  # noqa: E402
from a2alab.planner import PlannerAgent, planner_card  # noqa: E402
from a2alab.serve import port, running, url  # noqa: E402

H = {"A2A-Version": "1.0"}


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


async def last(base, req, **kw):
    out = []
    async with open_client(base, **kw) as c:
        async for r in c.send_message(req):
            out.append(r)
    return out


async def c1(m):
    with running((make_app(agents.flights_card(url(1)), agents.FlightsAgent()), port(1))):
        r = httpx.post(url(1) + "/", json=m.build_request("Berlin to Lisbon on 2027-03-12", "p-1", 7), headers=H)
    yield "a live agent accepts your request", r.status_code == 200 and "result" in r.json()
    yield "the reply carries your request id 7", r.json().get("id") == 7
    yield "your message id p-1 is in the request", m.build_request("x", "p-1")["params"]["message"]["messageId"] == "p-1"
    text, data = m.read_reply(r.json())
    yield "text part read: '2 flights ...'", text.startswith("2 flights")
    yield "data part read: SK205 and SK101", [f["id"] for f in data.get("flights", [])] == ["SK205", "SK101"]
    yield "a reply with no data part gives {}", m.read_reply(
        {"result": {"message": {"parts": [{"text": "hi"}, {"text": "there"}]}}}) == ("hi there", {})


async def c2(m):
    with running((make_app(m.trains_card(url(2)), agents.HotelsAgent()), port(2))):
        card = httpx.get(url(2) + "/.well-known/agent-card.json").json()
    findings = cardlint.lint(card)
    yield f"linter score 100 (yours: {cardlint.score(findings)})", not findings
    for _, msg in findings:
        print("         -", msg)
    words = lambda t: {w[:5] for w in re.findall(r"[a-z]+", t.lower())}
    want = words("trains Berlin Hamburg")
    best = max((len(want & words(" ".join([*s.get("tags", []), s["name"], *s.get("examples", [])])))
                for s in card["skills"]), default=0)
    yield f"the router finds you: 3 shared words (yours: {best})", best == 3


async def c3(m):
    with running((make_app(agents.booking_card(url(3)), m.SeatBooking()), port(3))):
        tid = cid = None
        states, ids = [], set()
        for text in ["Book SK205", "name: Ana Lima", "seat: aisle"]:
            try:
                t = (await last(url(3), request(text, task_id=tid, context_id=cid)))[-1].task
            except Exception:
                break                       # the task already ended, so a third message is refused
            tid, cid = t.id, t.context_id
            states.append(STATE[t.status.state])
            ids.add(t.id)
    yield f"states: ask, ask, completed (yours: {states})", states == ["input-required", "input-required", "completed"]
    yield "one task all the way", len(ids) == 1
    data = get_data_parts(t.artifacts[0].parts)[0] if t.artifacts else {}
    yield f"artifact has name and seat (yours: {data})", data.get("name") == "Ana Lima" and data.get("seat") == "aisle"


async def c4(m):
    with running((make_app(agents.report_card(url(4)), m.VisaReport(0.02)), port(4))):
        ev = await last(url(4), request("Report: Berlin to Lisbon on 2027-03-12 for 3 nights"), streaming=True)
    notes = [p.text for r in ev if r.HasField("status_update") for p in r.status_update.status.message.parts]
    yield f"12 streamed events (yours: {len(ev)})", len(ev) == 12
    yield "last step is 'step 6/6: Checking visas'", bool(notes) and notes[-1] == "step 6/6: Checking visas"


async def c5(m):
    out = await m.build_graph().ainvoke({"total_usd": 441})
    yield f"441 USD -> 405.72 EUR (yours: {out.get('total_eur')})", out.get("total_eur") == 405.72
    two = await m.build_graph().ainvoke({"total_usd": 100})
    yield f"100 USD -> 92.0 EUR (yours: {two.get('total_eur')})", two.get("total_eur") == 92.0
    yield "the verdict shows both amounts", "441" in out["verdict"] and "405.72" in out["verdict"]


async def c6(m):
    with running((make_app(agents.booking_card(url(3)), agents.BookingAgent()), port(3))):
        a = await m.ask_agent(url(3), "Book SK205")
        yield "first call: the agent asks for the name", a["state"] == "input-required" and "name" in a["text"]
        yield "it returns task_id and context_id", bool(a.get("task_id")) and bool(a.get("context_id"))
        b = await m.ask_agent(url(3), "name: Ana Lima", a.get("task_id"), a.get("context_id"))
    yield f"second call: booked (yours: {b['text'][:40]!r})", b["text"] == "Booked SK205 for Ana Lima"


async def c7(m):
    now = [0.0]
    b = m.PatientBreaker(threshold=3, cooldown=2.0, max_cooldown=5.0, clock=lambda: now[0])

    def bad():
        raise TimeoutError

    def tries(fn):
        try:
            return b.call(fn)
        except Exception as e:
            return type(e).__name__
    first = [tries(bad) for _ in range(4)]
    yield "opens after 3 failures", first == ["TimeoutError"] * 3 + ["CircuitOpen"]
    now[0] = 2.1
    tries(bad)                                              # test call fails: re-open, cool-down 4 s
    now[0] = 5.0
    yield "after one re-open it still waits at +2.9 s", tries(lambda: "ok") == "CircuitOpen"
    now[0] = 6.2
    yield "after 4 s it does send a test call", tries(bad) == "TimeoutError"    # re-opens: 8 s, capped at 5 s
    now[0] = 11.3
    yield "the cool-down is capped at max_cooldown (5 s)", tries(lambda: "ok") == "ok" and b.state == "closed"
    now[0] = 0.0                                            # a second breaker, far from its limit: 2 -> 4 -> 8 s
    b = m.PatientBreaker(threshold=1, cooldown=2.0, max_cooldown=30.0, clock=lambda: now[0])
    tries(bad)
    now[0] = 2.1
    tries(bad)
    now[0] = 6.2
    tries(bad)
    now[0] = 13.2
    early = tries(lambda: "ok")
    now[0] = 14.3
    yield "it doubles: 2, 4, then 8 s", early == "CircuitOpen" and tries(lambda: "ok") == "ok"
    yield f"a success resets the cool-down to 2 s (yours: {b.cooldown:g})", b.cooldown == 2.0


async def c8(m):
    with running((make_app(agents.flights_card(url(1)), agents.FlightsAgent()), port(1)),
                 (make_app(agents.hotels_card(url(2)), m.FloodHotels()), port(2)),
                 (make_app(planner_card(url(5)), PlannerAgent(url(1), url(2))), port(5))):
        t0 = time.perf_counter()
        t = (await last(url(5), request("Berlin to Lisbon on 2027-03-12 for 3 nights")))[-1].task
        secs = time.perf_counter() - t0
    text = t.artifacts[0].parts[0].text
    yield f"the planner refuses the flood (it said: {text[:60]})", "5000 items" in text
    yield "your promise passes for this run", m.promise_kept(text, secs) is True
    yield "your promise fails a slow run", m.promise_kept(text, 3.0) is False
    yield "your promise fails a plan without the flight", m.promise_kept("no flight + no hotel = $0 (partial: x)", 0.1) is False
    yield "your promise fails a silent gap", m.promise_kept("flight SK205 + no hotel = $118", 0.1) is False


async def c9(m):
    ready = load(HERE.parent / "s09_capstone" / "l9_3_ready_check.py")
    with running((make_app_or(m, url(3)), port(3))):
        rows = ready.check(url(3), token="viewer-token-456", text="Book SK205")
    for label, ok, why in rows:
        yield f"{label} ({why})", ok


def make_app_or(m, base):
    return m.build_app(base)


CHECKS = {1: c1, 2: c2, 3: c3, 4: c4, 5: c5, 6: c6, 7: c7, 8: c8, 9: c9}


async def run(n: int, solution=False) -> bool:
    folder = HERE / "solutions" if solution else HERE
    path = next(folder.glob(f"s{n}_*.py"))
    print(f"practice {n}  {path.relative_to(HERE.parent).as_posix()}")
    good = total = 0
    try:
        async for label, ok in CHECKS[n](load(path)):
            total += 1
            good += bool(ok)
            print(f"  {'PASS' if ok else 'FAIL'}  {label}")
    except NotImplementedError as e:
        print(f"  FAIL  not written yet: {e}")
        return False
    except Exception as e:
        print(f"  FAIL  stopped with {type(e).__name__}: {e}")
        return False
    print(f"  {good}/{total} checks passed")
    return good == total


def main(argv) -> int:
    solution = "--solution" in argv
    nums = list(CHECKS) if "--all" in argv else [int(a) for a in argv if a.isdigit()]
    if not nums or any(n not in CHECKS for n in nums):
        print(__doc__)
        return 2
    results = [asyncio.run(run(n, solution)) for n in nums]
    if len(nums) > 1:
        print(f"{sum(results)}/{len(nums)} practice tasks pass")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
