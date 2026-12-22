# A2A Protocol in Production: Agents That Work Together — course code

Every lecture is one Python file you run with ONE command. Everything is free: no API key, no paid
service, no cloud account. The agents use fixed demo data (a small travel company), so your numbers match ours.

Built and tested on 2026-12-21 with Python 3.13, a2a-sdk 1.4.1 (A2A protocol 1.0), langgraph 1.3.5,
mcp 2.4.0, opentelemetry-sdk 1.46.2, uv 0.11.

## Setup (once)

1. Install **uv** (it also installs Python 3.12+ for you):
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Get this folder (download the zip or `git clone`), open a terminal in it, then:
   ```
   uv sync
   uv run s01_start/l1_3_check_setup.py
   ```
   The last line must say `setup OK`. If ports 9100-9159 are busy, set another base port:
   PowerShell `$env:A2A_BASE_PORT="9300"`, Windows cmd `set A2A_BASE_PORT=9300`, macOS/Linux `export A2A_BASE_PORT=9300`.
3. Optional, only for lecture 5.4: [Ollama](https://ollama.com) with `ollama pull qwen2.5:1.5b`.
   Without it, 5.4 uses a stand-in server with a prepared reply (it says so) and still runs.
   With it, you can also try your own sentence: `uv run s05_frameworks/l5_4_llm_brain.py "Get me from Berlin to Lisbon next Friday"`.

## Run a lecture, then check your result

```
uv run s03_tasks/l3_3_multi_turn.py            # run it
uv run tools/check.py s03_tasks/l3_3_multi_turn.py   # compare with expected/ -> MATCH or a diff
uv run tools/check.py --all                    # every lecture
uv run pytest -q                               # all tests (about 2 minutes)
uv run practice/check.py 1                          # your practice task for section 1
```
`check.py` hides things that change every run (ids, timings). Lines starting with `~` are live progress
and differ by machine speed; they are skipped.

## Lectures

| Section | Files |
|---|---|
| 1 Start here | `s01_start/` l1_1 trip preview, l1_2 the raw wire, l1_3 setup check |
| 2 Agent cards | `s02_cards/` l2_1 card, l2_2 discovery by skill, l2_3 card linter, l2_4 extended card |
| 3 Tasks | `s03_tasks/` l3_1 message vs task, l3_2 artifacts, l3_3 multi-turn, l3_4 get/list/cancel |
| 4 Streaming & push | `s04_streaming/` l4_1 SSE, l4_2 resubscribe, l4_3 webhooks, l4_4 webhook security |
| 5 Frameworks | `s05_frameworks/` l5_1 LangGraph inside A2A, l5_2 JSON-RPC + REST, l5_3 curl, l5_4 local LLM brain |
| 6 A2A + MCP | `s06_mcp/` l6_1 agent uses an MCP tool, l6_2 MCP gateway to A2A agents |
| 7 Production | `s07_production/` errors, idempotent retries, circuit breaker, auth, tracing, untrusted output, SQLite tasks |
| 8 Testing | `s08_testing/` unit tests, contract tests, interop suite (Project 3), chaos tests |
| 9 Capstone | `s09_capstone/` travel planner (Project 1), AP2 payments concept, readiness check |

Shared code lives in `a2alab/` (agents, app builder, client helpers, auth, planner, breaker, card linter).

## Practice tasks (one per section, each with a self-check)

Open the starter file, do the task, run the check. A starter fails until you finish it; our solution is in
`practice/solutions/` if you get stuck.
```
uv run practice/check.py 3              # check your work for section 3
uv run practice/check.py 3 --solution   # see our solution pass
```
| After | File | Task | Passes when |
|---|---|---|---|
| 1 | `practice/s1_wire.py` | Build a SendMessage request and read the reply, plain JSON | a live agent answers you, 6/6 |
| 2 | `practice/s2_trains_card.py` | Write a card for a trains agent | linter 100, the router picks you |
| 3 | `practice/s3_seat_booking.py` | Make the booking agent also ask window or aisle | 3 turns, one task, `seat` in the artifact |
| 4 | `practice/s4_visa_step.py` | Add a sixth step to the report agent | 12 streamed events |
| 5 | `practice/s5_currency_node.py` | Add a currency node to the LangGraph graph | 441 USD -> 405.72 EUR |
| 6 | `practice/s6_gateway_turns.py` | Let the gateway continue a task | a booking finishes in two calls |
| 7 | `practice/s7_patient_breaker.py` | Double the breaker's cool-down on each re-open | 6/6 with a fake clock |
| 8 | `practice/s8_chaos_case.py` | Add a fifth chaos case: 5,000 hotels | the planner refuses it, your promise holds |
| 9 | `practice/s9_go_live.py` | Take a draft agent to go-live | 10/10 readiness checks |

## Projects
1. **Travel planner** (`s09_capstone/l9_1_trip_planner.py`, lecture 9.1): five secured agents, discovery, parallel fan-out, streaming, multi-turn booking.
2. **Secured, traced MCP gateway** (`projects/project2_gateway.py`, after section 7): the gateway holds the token, one trace per question, both agents behind it score 10/10.
3. **Interop test suite** (`s08_testing/l8_3_interop_suite.py`, lecture 8.3): point `AGENTS` at your own agents.

Check your own live agent: `uv run s09_capstone/l9_3_ready_check.py https://your-agent --token YOUR_TOKEN --text "a harmless question it understands"` (sent 20+ times: never a booking)

Note on AP2 (lecture 9.2): it is a concept simulation with a standard-library signature, not the AP2 SDK and no real payments.

MIT licence. Demo tokens in `a2alab/auth.py` are for localhost only.
