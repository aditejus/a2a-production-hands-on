"""Practice 7 (after section 7): a breaker that waits longer each time.   Check:  uv run practice/check.py 7
Pure Python. Each time the test call fails and the breaker RE-opens, the cool-down doubles, up to max_cooldown.
A success closes the breaker and puts the cool-down back to its first value."""


class CircuitOpen(Exception):
    pass


class PatientBreaker:
    def __init__(self, threshold=3, cooldown=2.0, max_cooldown=30.0, clock=None):
        self.threshold, self.first_cooldown, self.max_cooldown, self.clock = threshold, cooldown, max_cooldown, clock
        self.cooldown = cooldown
        self.failures, self.opened_at, self.state = 0, 0.0, "closed"

    def call(self, fn):
        if self.state == "open":
            if self.clock() - self.opened_at < self.cooldown:
                raise CircuitOpen("circuit open: agent skipped")
            self.state = "half-open"
        try:
            result = fn()
        except Exception:
            self.failures += 1
            if self.state == "half-open" or self.failures >= self.threshold:
                self.state, self.opened_at = "open", self.clock()        # TODO: a re-open must double the cool-down
            raise
        self.failures, self.state = 0, "closed"                          # TODO: a success must reset it
        return result
