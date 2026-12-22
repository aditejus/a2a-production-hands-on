from a2a.helpers import new_data_part, new_text_part

from a2alab.agents import HotelsAgent, start_task


class FloodHotels(HotelsAgent):
    async def execute(self, context, event_queue):
        up = await start_task(context, event_queue)
        hotels = [{"name": f"Hotel {i}", "total": 50} for i in range(5000)]
        await up.add_artifact([new_text_part("5000 hotels"), new_data_part({"hotels": hotels})], name="hotel-options")
        await up.complete()


def promise_kept(text: str, seconds: float) -> bool:
    return bool(text) and seconds < 2.0 and "SK205" in text and "partial" in text
