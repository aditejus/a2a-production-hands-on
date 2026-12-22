"""Practice 3 (after section 3): one more question.   Check:  uv run practice/check.py 3
Finish the agent so it asks for a seat preference (window or aisle) when it is missing, then books.
Three messages, ONE task: 'Book SK205' -> 'name: Ana Lima' -> 'seat: aisle'. The artifact data needs name + seat."""
from a2a.helpers import new_data_part, new_text_part
from a2a.server.agent_execution import AgentExecutor
from a2a.types import Role

from a2alab.agents import start_task


class SeatBooking(AgentExecutor):
    async def execute(self, context, event_queue):
        history = list(context.current_task.history) if context.current_task else []
        up = await start_task(context, event_queue)
        fields = {}
        for m in history + [context.message]:                 # remember what was said earlier in this task
            if m.role == Role.ROLE_USER:
                for p in m.parts:
                    key, _, value = p.text.partition(":")
                    if value:
                        fields[key.strip().lower()] = value.strip()
        if "name" not in fields:
            await up.requires_input(up.new_agent_message([new_text_part("What is the traveller's name? 'name: ...'")]))
            return
        # TODO: ask for the seat the same way
        await up.add_artifact([new_text_part("Booked"), new_data_part({"name": fields["name"]})], name="booking")
        await up.complete()

    async def cancel(self, context, event_queue):
        raise NotImplementedError
