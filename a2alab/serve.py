"""Start A2A servers inside one script, so every lecture runs with ONE command.

Each server is a real uvicorn HTTP server on 127.0.0.1 (a real port, real HTTP), started in a background
thread and stopped when the `with` block ends. Ports come from A2A_BASE_PORT (default 9100) so you can move
them if 9100-9199 is busy on your machine.
"""
from __future__ import annotations

import contextlib
import logging
import os
import socket
import threading
import time

import uvicorn

# The SDK logs a harmless "Dispatcher task is not running" warning when a task finishes very fast.
# We hide only that logger's warnings so the lecture output stays readable.
logging.getLogger("a2a.server.events.event_queue_v2").setLevel(logging.ERROR)

BASE_PORT = int(os.environ.get("A2A_BASE_PORT", "9100"))


def port(n: int) -> int:
    """The n-th course port (9100 + n by default)."""
    return BASE_PORT + n


def url(n: int) -> str:
    return f"http://127.0.0.1:{port(n)}"


class Background:
    def __init__(self, app, p: int):
        self.port = p
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=p, log_level="error",
                                                    lifespan="off"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def start(self):
        self.thread.start()
        deadline = time.time() + 10
        while time.time() < deadline:
            if self.server.started:
                return self
            with contextlib.suppress(OSError):
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
            time.sleep(0.05)
        raise RuntimeError(f"server on port {self.port} did not start (is the port busy? set A2A_BASE_PORT)")

    def stop(self):
        self.server.should_exit = True
        self.thread.join(timeout=5)


@contextlib.contextmanager
def running(*apps_and_ports):
    """with running((app, 9101), (app2, 9102)): ...  -> servers are up inside the block."""
    started = []
    try:
        for app, p in apps_and_ports:
            started.append(Background(app, p).start())
        yield started
    finally:
        for s in reversed(started):
            s.stop()
