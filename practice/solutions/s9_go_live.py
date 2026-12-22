from a2alab import agents, auth
from a2alab.app import make_app


def build_app(base_url: str):
    return make_app(agents.booking_card(base_url, version="1.0.0", **auth.security_fields()), agents.BookingAgent(),
                    middleware=auth.MIDDLEWARE)
