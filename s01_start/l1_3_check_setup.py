"""Lecture 1.3 - Check your setup (run this first if anything fails).

Run:  uv run s01_start/l1_3_check_setup.py
"""
import importlib.metadata as md
import platform
import socket
import sys

from a2alab.serve import BASE_PORT

print(f"~ Python        {platform.python_version()}  ({'OK' if sys.version_info >= (3, 12) else 'need 3.12+'})")
for pkg in ["a2a-sdk", "httpx", "uvicorn", "langgraph", "mcp", "opentelemetry-sdk", "sqlalchemy", "pytest"]:
    try:
        print(f"~ {pkg:17} {md.version(pkg)}")   # '~': your versions may be newer
    except md.PackageNotFoundError:
        print(f"{pkg:17} MISSING -> run: uv sync")
busy = []
for p in range(BASE_PORT, BASE_PORT + 60):
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", p)) == 0:
            busy.append(p)
print(f"ports {BASE_PORT}-{BASE_PORT + 59}: " + ("all free" if not busy else f"busy {busy} -> set A2A_BASE_PORT=9300"))
try:
    import httpx
    up = httpx.get("http://localhost:11434/api/tags", timeout=1).status_code == 200
except Exception:
    up = False
print("~ Ollama        " + ("running (optional, used in lecture 5.4)" if up else
                         "not running (optional: only lecture 5.4 uses it, and it falls back to rules)"))
print("setup OK" if not busy and sys.version_info >= (3, 12) else "fix the lines above, then run again")
