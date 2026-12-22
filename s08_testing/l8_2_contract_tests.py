"""Lecture 8.2 - Contract tests: promises every agent keeps.

Run:  uv run s08_testing/l8_2_contract_tests.py   (runs pytest on tests/test_contract.py)
Same tests run against all 4 agents (pytest parametrize): card served and lint-clean, the reply
carries readable text, and an unknown task id gives error -32001. Add an agent: it gets checked too.
"""
import subprocess
import sys

r = subprocess.run([sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider", "tests/test_contract.py"],
                   capture_output=True, text=True)
print("\n".join(l for l in r.stdout.splitlines() if "PASSED" in l or "FAILED" in l or " passed" in l or " failed" in l))
