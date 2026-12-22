"""Practice 8 (after section 8): a fifth chaos case.   Check:  uv run practice/check.py 8
1) FloodHotels: an agent that answers with 5,000 hotels.
2) promise_kept(text, seconds): True only if the planner answered in under 2 s, still has flight SK205, and says
   the plan is partial."""
from a2alab.agents import HotelsAgent


class FloodHotels(HotelsAgent):
    pass            # your code here: override execute (lecture 7.6's BadHotels shows how)


def promise_kept(text: str, seconds: float) -> bool:
    return True     # your code here
