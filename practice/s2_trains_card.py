"""Practice 2 (after section 2): write a card for a trains agent.   Check:  uv run practice/check.py 2
Reach 100/100 in the linter, and make the lecture 2.2 router pick you for 'Trains Berlin to Hamburg tomorrow'."""
from a2alab import auth  # noqa: F401  (you will need auth.security_fields())
from a2alab.app import make_card, skill


def trains_card(base_url: str):
    return make_card("trains", "trains", base_url, [skill("t", "t", "trains", [], [])], version="v1")
