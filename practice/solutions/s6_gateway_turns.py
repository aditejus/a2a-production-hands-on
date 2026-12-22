from a2a.helpers import get_text_parts

from a2alab.client import STATE, open_client, request


async def ask_agent(base_url: str, text: str, task_id: str | None = None, context_id: str | None = None) -> dict:
    """Returns {"text", "state", "task_id", "context_id"}. The agent answers with a task."""
    async with open_client(base_url) as c:
        async for r in c.send_message(request(text, task_id=task_id, context_id=context_id)):
            t = r.task
    parts = t.artifacts[0].parts if t.artifacts else t.status.message.parts
    return {"text": " ".join(get_text_parts(parts)), "state": STATE[t.status.state],
            "task_id": t.id, "context_id": t.context_id}
