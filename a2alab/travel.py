"""The course's shared example: a small travel company whose agents work together.

All data is made up and fixed, so every run gives the same numbers on every machine (prices in USD).
The "brains" are plain Python rules, so no model or API key is needed. Lecture 5.4 shows how to swap a
brain for a local model (Ollama) without changing anything on the A2A side.
"""
from __future__ import annotations

import re

FLIGHTS = [
    # id, from, to, day, depart, arrive, price, seats
    {"id": "SK101", "from": "Berlin", "to": "Lisbon", "day": "2027-03-12", "depart": "07:10", "arrive": "09:35", "price": 142, "seats": 9},
    {"id": "SK205", "from": "Berlin", "to": "Lisbon", "day": "2027-03-12", "depart": "13:40", "arrive": "16:05", "price": 118, "seats": 2},
    {"id": "SK309", "from": "Berlin", "to": "Lisbon", "day": "2027-03-12", "depart": "19:55", "arrive": "22:20", "price": 96, "seats": 0},
    {"id": "SK102", "from": "Lisbon", "to": "Berlin", "day": "2027-03-15", "depart": "10:15", "arrive": "14:30", "price": 131, "seats": 14},
    {"id": "SK411", "from": "Toronto", "to": "Tokyo", "day": "2027-04-02", "depart": "12:00", "arrive": "15:20", "price": 812, "seats": 5},
    {"id": "SK412", "from": "Tokyo", "to": "Toronto", "day": "2027-04-09", "depart": "17:30", "arrive": "16:10", "price": 779, "seats": 7},
]

HOTELS = [
    {"id": "H-LIS-1", "city": "Lisbon", "name": "Alfama Courtyard", "per_night": 89, "rating": 4.6},
    {"id": "H-LIS-2", "city": "Lisbon", "name": "Harbour View Rooms", "per_night": 64, "rating": 4.1},
    {"id": "H-LIS-3", "city": "Lisbon", "name": "Avenida Grand", "per_night": 210, "rating": 4.8},
    {"id": "H-TYO-1", "city": "Tokyo", "name": "Shinjuku Capsule Plus", "per_night": 48, "rating": 4.0},
    {"id": "H-TYO-2", "city": "Tokyo", "name": "Asakusa Garden Inn", "per_night": 132, "rating": 4.7},
]

CITIES = sorted({f["from"] for f in FLIGHTS} | {f["to"] for f in FLIGHTS} | {h["city"] for h in HOTELS})
DATE = re.compile(r"20\d\d-\d\d-\d\d")


def find_cities(text: str) -> list[str]:
    """Cities in the order they appear in the text."""
    hits = [(text.lower().find(c.lower()), c) for c in CITIES if c.lower() in text.lower()]
    return [c for _, c in sorted(hits)]


def search_flights(origin: str, dest: str, day: str | None = None, max_price: int | None = None) -> list[dict]:
    out = [f for f in FLIGHTS if f["from"] == origin and f["to"] == dest and f["seats"] > 0]
    if day:
        out = [f for f in out if f["day"] == day]
    if max_price is not None:
        out = [f for f in out if f["price"] <= max_price]
    return sorted(out, key=lambda f: f["price"])


def search_hotels(city: str, nights: int, max_per_night: int | None = None) -> list[dict]:
    out = [h for h in HOTELS if h["city"] == city]
    if max_per_night is not None:
        out = [h for h in out if h["per_night"] <= max_per_night]
    return [{**h, "nights": nights, "total": h["per_night"] * nights}
            for h in sorted(out, key=lambda h: (-h["rating"], h["per_night"]))]


def parse_trip(text: str) -> dict:
    """'Berlin to Lisbon on 2027-03-12 for 3 nights, budget 600' -> fields (missing ones are None)."""
    cities = find_cities(text)
    days = DATE.findall(text)
    nights = re.search(r"(\d+)\s*nights?", text)
    budget = re.search(r"budget\D{0,6}(\d+)", text, re.I)
    return {"from": cities[0] if len(cities) > 0 else None,
            "to": cities[1] if len(cities) > 1 else None,
            "day": days[0] if days else None,
            "nights": int(nights.group(1)) if nights else None,
            "budget": int(budget.group(1)) if budget else None}
