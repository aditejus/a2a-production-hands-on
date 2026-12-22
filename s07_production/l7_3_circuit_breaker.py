"""Lecture 7.3 - A circuit breaker for an agent that is down.

Run:  uv run s07_production/l7_3_circuit_breaker.py
The hotels agent is 'hung': its port accepts connections but never answers, so each call waits for
the full 1 s time limit. Without a breaker every user request pays that cost. With one, after 3 failures in a row we stop
calling for 2 s and answer at once with a fallback; then one test call checks if it is back.
"""
import asyncio
import socket
import time

from a2alab import agents
from a2alab.app import make_app
from a2alab.breaker import Breaker, CircuitOpen
from a2alab.client import open_client, request
from a2alab.serve import Background, port, url

# a 'hung' agent: the OS accepts the connection, but no program ever reads or answers it
hung = socket.socket()
hung.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
hung.bind(("127.0.0.1", port(9)))
hung.listen(50)
HOTELS = url(9)                       # one address all the way through: hung first, healthy later


async def ask_hotels(base):
    async with open_client(base, timeout=1.0) as c:
        async for r in c.send_message(request("Hotels in Lisbon for 3 nights")):
            return "".join(p.text for p in r.task.artifacts[0].parts[:1])


async def one(i, b, base):
    t0 = time.perf_counter()
    try:
        out = await b.call(ask_hotels, base)
    except CircuitOpen:
        out = "fallback: 'hotel search is busy, showing flights only'"
    except Exception as e:
        out = f"failed ({type(e).__name__})"
    print(f"  call {i}: {time.perf_counter() - t0:4.2f} s  breaker={b.state:9} {out}")


async def main():
    b = Breaker(threshold=3, cooldown=2.0)
    print("agent hung:")
    for i in range(1, 7):
        await one(i, b, HOTELS)
    print("...2 s later the agent is back (we start it) and the breaker lets one test call through:")
    hung.close()                      # the hung process is gone; the real agent starts on the same port
    srv = Background(make_app(agents.hotels_card(HOTELS), agents.HotelsAgent()), port(9)).start()
    await asyncio.sleep(2.1)
    for i in range(7, 9):
        await one(i, b, HOTELS)
    srv.stop()


asyncio.run(main())
