"""A circuit breaker: stop calling an agent that keeps failing, try again after a cool-down.

closed     -> calls go through; count failures in a row
open       -> after `threshold` failures, calls fail at once (no waiting on a dead agent)
half-open  -> after `cooldown` seconds, let ONE call through; success closes, failure re-opens
"""
from __future__ import annotations

import asyncio
import time


class CircuitOpen(Exception):
    pass


class Breaker:
    def __init__(self, threshold=3, cooldown=2.0, clock=time.monotonic):
        self.threshold, self.cooldown, self.clock = threshold, cooldown, clock
        self.failures, self.opened_at, self.state = 0, 0.0, "closed"

    async def call(self, fn, *args, **kw):
        if self.state == "open":
            if self.clock() - self.opened_at < self.cooldown:
                raise CircuitOpen("circuit open: agent skipped")
            self.state = "half-open"
        elif self.state == "half-open":
            raise CircuitOpen("circuit half-open: a test call is already running")
        try:
            result = await fn(*args, **kw)
        except asyncio.CancelledError:        # our own side gave up: not the agent's failure, so don't count it
            if self.state == "half-open":
                self.state, self.opened_at = "open", self.clock()     # the test is undecided: wait and test again
            raise
        except Exception:
            self.failures += 1
            if self.state == "half-open" or self.failures >= self.threshold:
                self.state, self.opened_at = "open", self.clock()
            raise
        self.failures, self.state = 0, "closed"
        return result
