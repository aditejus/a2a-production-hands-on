"""Lecture 1.1 - What you will build: five agents plan and book one trip.

Run:  uv run s01_start/l1_1_trip_preview.py
This is the final project (lecture 9.1), run on day one so you see where the course goes.
"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[1] / "s09_capstone" / "l9_1_trip_planner.py"),
               run_name="__main__")
