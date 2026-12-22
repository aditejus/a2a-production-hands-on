"""Lecture 7.4 - Who is calling? Authentication and per-skill permissions.

Run:  uv run s07_production/l7_4_auth.py
1) The card DECLARES how to log in (Bearer token or X-API-Key header).
2) The client reads the card and attaches the right credential itself (AuthInterceptor).
3) The agent knows WHO called and checks scopes: reading needs travel:read, booking needs travel:book.
"""
import asyncio

from a2a.client.auth import AuthInterceptor, InMemoryContextCredentialStore
from a2a.client.client import ClientCallContext
from a2a.helpers import new_text_part
from a2a.server.agent_execution import AgentExecutor

from a2alab import auth
from a2alab.agents import request_fields, start_task
from a2alab.app import make_app, make_card, skill
from a2alab.client import STATE, open_client, parts_text, request
from a2alab.serve import port, running, url


class GuardedBooking(AgentExecutor):
    async def execute(self, context, event_queue):
        text, _ = request_fields(context)
        up = await start_task(context, event_queue)
        who, scopes = context.call_context.user.user_name, auth.scopes_of(context)
        try:
            # understand the message first; the ACTION it leads to checks the scope, whatever the wording was
            done = self.book(text, scopes) if "book" in text.lower() else self.lookup(text, scopes)
        except PermissionError as e:
            await up.reject(up.new_agent_message([new_text_part(f"{who} lacks scope {e}")]))
            return
        await up.complete(up.new_agent_message([new_text_part(f"ok for {who}: {done}")]))

    def lookup(self, text, scopes):
        auth.need("travel:read", scopes)
        return f"looked up {text.split()[-1]}"

    def book(self, text, scopes):
        auth.need("travel:book", scopes)              # the check sits on the line before the booking
        return f"booked {text.split()[-1]}"

    async def cancel(self, context, event_queue):
        raise NotImplementedError


card = make_card("Booking agent (secured)", "Reads and books flights for authenticated callers only.", url(3),
                 [skill("book", "Book", "Book or look up flights.", ["booking"], ["Book SK205"])],
                 **auth.security_fields())


async def call(text, creds=None, scheme="bearer"):
    store = InMemoryContextCredentialStore()
    ctx = None
    if creds:
        await store.set_credentials("session-1", scheme, creds)
        ctx = ClientCallContext(state={"sessionId": "session-1"})
    try:
        async with open_client(url(3), interceptors=[AuthInterceptor(store)]) as c:
            async for r in c.send_message(request(text), context=ctx):
                t = r.task
        return f"[{STATE[t.status.state]}] {parts_text(t.status.message.parts)}"
    except Exception as e:
        return f"refused: {type(e).__name__} {str(e)[:30]}"


async def main():
    print("card says log in with:", sorted(card.security_schemes), "\n")
    cases = [("Lookup SK205", None, "bearer", "no credentials"),
             ("Lookup SK205", "wrong-token", "bearer", "wrong token"),
             ("Lookup SK205", "viewer-token-456", "bearer", "dashboard (read only), bearer"),
             ("Please book SK205", "viewer-token-456", "bearer", "dashboard tries to book"),
             ("Book SK205", "planner-token-123", "apiKey", "trip planner, X-API-Key header")]
    for text, creds, scheme, label in cases:
        print(f"{label:32} -> {await call(text, creds, scheme)}")


with running((make_app(card, GuardedBooking(), middleware=auth.MIDDLEWARE), port(3))):
    asyncio.run(main())
