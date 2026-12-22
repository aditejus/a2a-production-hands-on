"""Lecture 9.3 - Production readiness check: one command scores a live agent.

Run:  uv run s09_capstone/l9_3_ready_check.py              (checks two demo agents)
      uv run s09_capstone/l9_3_ready_check.py https://your-agent.example.com --token YOUR_TOKEN   (checks yours)
      add --text "..." with a harmless question your agent understands. It is sent more than 20 times:
      never use a request that books, pays or sends anything. Checks the JSON-RPC interface named in the card.
Ten checks a reviewer would make before go-live. Each prints PASS/FAIL and why.
"""
import argparse
import statistics
import time

import httpx

from a2alab import agents, auth, cardlint
from a2alab.app import make_app
from a2alab.serve import port, running, url

H = {"A2A-Version": "1.0"}


def rpc(base, method, params, headers=None):
    return httpx.post(base, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
                      headers={**H, **(headers or {})}, timeout=10)


def check(base, token=None, text="Hotels in Lisbon for 2 nights"):
    auth_h = {"Authorization": f"Bearer {token}"} if token else {}
    res = []
    r = httpx.get(base + "/.well-known/agent-card.json", timeout=10)
    card = r.json() if r.status_code == 200 else {}
    res.append(("card served at well-known path", r.status_code == 200, f"HTTP {r.status_code}"))
    rpc_url = next((i["url"] for i in card.get("supportedInterfaces", []) if i.get("protocolBinding") == "JSONRPC"), base + "/")
    errs = [m for l, m in cardlint.lint(card) if l == "error"]
    res.append(("card has no lint errors", not errs, "; ".join(errs)[:60] or "clean"))
    res.append(("card declares auth", bool(card.get("securitySchemes")), ",".join(sorted(card.get("securitySchemes", {})))))
    anon = rpc(rpc_url, "GetTask", {"id": "x"})
    res.append(("calls without a token are refused", anon.status_code in (401, 403), f"HTTP {anon.status_code}"))
    msg = {"message": {"role": "ROLE_USER", "messageId": "ready-1", "parts": [{"text": text}]}}
    ok = rpc(rpc_url, "SendMessage", msg, auth_h)
    res.append(("a normal request succeeds", "result" in ok.json(), f"HTTP {ok.status_code}"))
    nf = rpc(rpc_url, "GetTask", {"id": "no-such"}, auth_h).json().get("error", {}).get("code")
    res.append(("unknown task -> -32001", nf == -32001, f"code {nf}"))
    um = rpc(rpc_url, "Nope", {}, auth_h).json().get("error", {}).get("code")
    res.append(("unknown method -> -32601", um == -32601, f"code {um}"))
    streams = card.get("capabilities", {}).get("streaming", False)
    s = rpc(rpc_url, "SendStreamingMessage", msg, auth_h)
    honest = (s.headers.get("content-type", "").startswith("text/event-stream")) == bool(streams)
    res.append(("streaming flag matches behaviour", honest, f"card says {bool(streams)}"))
    times = []
    for _ in range(20):
        t0 = time.perf_counter()
        rpc(rpc_url, "SendMessage", msg, auth_h)
        times.append((time.perf_counter() - t0) * 1000)
    p95 = sorted(times)[18]
    res.append(("p95 latency under 500 ms (20 calls)", p95 < 500, f"median {statistics.median(times):.0f} ms"))
    https = all(cardlint.safe_url(i["url"]) for i in card.get("supportedInterfaces", []))
    res.append(("https outside localhost", https, "ok" if https else "plain http on a network"))
    return res


def report(name, base, token=None, **kw):
    rows = check(base, token, **kw)
    print(f"\n{name}  {base}")
    for label, ok, why in rows:
        print(f"  {'PASS' if ok else 'FAIL'}  {label:38} {why}")
    print(f"  score {sum(ok for _, ok, _ in rows)}/{len(rows)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url", nargs="?")
    ap.add_argument("--token")
    ap.add_argument("--text", default="Hotels in Lisbon for 2 nights")
    a = ap.parse_args()
    if a.url:
        report("your agent", a.url.rstrip("/"), a.token, text=a.text)
        return
    quick = make_app(agents.hotels_card(url(2)), agents.HotelsAgent())
    ready = make_app(agents.hotels_card(url(3), **auth.security_fields()), agents.HotelsAgent(),
                     middleware=auth.MIDDLEWARE)
    with running((quick, port(2)), (ready, port(3))):
        report("demo agent, as first written", url(2))
        report("same agent, secured", url(3), token="viewer-token-456")


if __name__ == "__main__":
    main()
