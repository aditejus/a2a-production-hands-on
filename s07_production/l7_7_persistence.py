"""Lecture 7.7 - Keep tasks when the agent restarts (SQLite task store).

Run:  uv run s07_production/l7_7_persistence.py
The default InMemoryTaskStore forgets every task on restart, so a caller holding a task id gets
'Task not found'. DatabaseTaskStore keeps them in a database (SQLite here; Postgres/MySQL in production,
same code, different URL).
"""
import asyncio
from pathlib import Path

from a2a.server.tasks import DatabaseTaskStore, InMemoryTaskStore
from a2a.types import GetTaskRequest
from sqlalchemy.ext.asyncio import create_async_engine

from a2alab import agents
from a2alab.app import make_app
from a2alab.client import STATE, open_client, request
from a2alab.serve import port, running, url

DB = Path(__file__).resolve().parent.parent / ".runtime" / "tasks.db"


async def make_store(kind):
    if kind == "memory":
        return InMemoryTaskStore()
    store = DatabaseTaskStore(create_async_engine(f"sqlite+aiosqlite:///{DB}"))
    await store.initialize()
    return store


def app_with(store):
    return make_app(agents.hotels_card(url(2)), agents.HotelsAgent(), task_store=store)


async def create_task():
    async with open_client(url(2)) as c:
        async for r in c.send_message(request("Hotels in Lisbon for 3 nights")):
            return r.task.id


async def get(task_id):
    try:
        async with open_client(url(2)) as c:
            t = await c.get_task(GetTaskRequest(id=task_id))
        return f"found, state={STATE[t.status.state]}, artifacts={[a.name for a in t.artifacts]}"
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def run(coro):
    return asyncio.run(coro)


DB.parent.mkdir(exist_ok=True)
DB.unlink(missing_ok=True)
for kind in ["memory", "sqlite"]:
    print(f"{kind} task store")
    store = run(make_store(kind))
    with running((app_with(store), port(2))):
        tid = run(create_task())
        print(f"  created task {tid[:8]}...   before restart: {run(get(tid))}")
    store = run(make_store(kind))   # "restart": memory -> a fresh empty store; sqlite -> same database file
    with running((app_with(store), port(2))):
        print(f"  after restart: {run(get(tid))}")
print(f"\nSQLite file: .runtime/tasks.db ({DB.stat().st_size} bytes)")
