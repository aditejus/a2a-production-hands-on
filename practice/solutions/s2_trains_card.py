from a2alab import auth
from a2alab.app import make_card, skill


def trains_card(base_url: str):
    return make_card("Trains agent", "Finds train connections between two European cities, fastest first.", base_url,
                     [skill("search_trains", "Search trains", "Trains between two cities on a day. Send text or "
                            "{from, to, day}. Returns a text summary and a JSON list.",
                            ["travel", "trains", "rail"], ["Trains Berlin to Hamburg on 2027-03-12"])],
                     version="1.0.0", **auth.security_fields())
