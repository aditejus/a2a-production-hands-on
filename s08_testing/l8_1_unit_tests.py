"""Lecture 8.1 - Unit-test an agent without a network.

Run:  uv run s08_testing/l8_1_unit_tests.py   (runs pytest on tests/test_agents_unit.py)
httpx.ASGITransport plugs the test client straight into the agent app: real A2A JSON-RPC requests,
no ports, no servers to start, fast enough to run on every save.
"""
import subprocess
import sys

r = subprocess.run([sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider", "tests/test_agents_unit.py"],
                   capture_output=True, text=True)
print("\n".join(l for l in r.stdout.splitlines() if "PASSED" in l or "FAILED" in l or " passed" in l or " failed" in l))
