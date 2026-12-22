"""Practice 6 (after section 6): a gateway that can hold a conversation.   Check:  uv run practice/check.py 6
Lecture 6.2's gateway can start a booking but never finish it: it drops the task id. Let the caller pass task_id
and context_id, send them on, and return them, so a second call answers the agent's question."""
from a2a.helpers import get_text_parts

from a2alab.client import STATE, open_client, request


async def ask_agent(base_url: str, text: str, task_id: str | None = None, context_id: str | None = None) -> dict:
    """Returns {"text", "state", "task_id", "context_id"}. The agent answers with a task."""
    async with open_client(base_url) as c:
        async for r in c.send_message(request(text)):                    # TODO: continue the task when we have one
            t = r.task
    parts = t.artifacts[0].parts if t.artifacts else t.status.message.parts
    return {"text": " ".join(get_text_parts(parts)), "state": STATE[t.status.state]}
