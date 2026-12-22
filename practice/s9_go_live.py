"""Practice 9 (after section 9): take an agent from draft to 10 out of 10.   Check:  uv run practice/check.py 9
The booking agent below fails the readiness check. Fix the card and the app until it scores 10/10."""
from a2alab import agents
from a2alab.app import make_app


def build_app(base_url: str):
    return make_app(agents.booking_card(base_url, version="draft", streaming=True), agents.BookingAgent())
