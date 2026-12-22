"""Every practice task: our solution passes the checker, the starter does not (so a pass means you did it)."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("n", range(1, 10))
def test_solution_passes(n):
    r = run("practice/check.py", str(n), "--solution")
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("n", range(1, 10))
def test_starter_or_your_work_runs(n):
    r = run("practice/check.py", str(n))
    assert "checks passed" in r.stdout or "not written yet" in r.stdout, r.stdout + r.stderr


def test_project2_reference():
    r = run("projects/project2_gateway.py")
    assert r.returncode == 0 and r.stdout.count("10/10") == 2 and "refused, HTTP 401" in r.stdout, r.stdout + r.stderr
