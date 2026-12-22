"""Run a lecture and compare your output with the course's expected output.

    uv run tools/check.py s03_tasks/l3_3_multi_turn.py      one lecture
    uv run tools/check.py --all                             every lecture, one line each
    uv run tools/check.py --update s03_tasks/...            (course author) rewrite expected/

Things that change on every run (ids, timings, timestamps, trace ids) are masked before comparing,
so 'MATCH' means your run did the same thing as ours. Lines starting with '~' are live progress
(how many polls, which step was running at that instant) and are skipped: they differ by machine speed.
"""
from __future__ import annotations

import difflib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPECTED = ROOT / "expected"
BASE = int(os.environ.get("A2A_BASE_PORT", "9100"))
PORT = re.compile(r"(?<=:)\d{4,5}\b|(?<=ports )\d{4,5}\b|(?<=-)\d{4,5}\b")
MASKS = [
    (re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"), "<id>"),
    (re.compile(r"\b[0-9a-f]{32}\b"), "<trace-id>"),
    (re.compile(r"\b[0-9a-f]{16}\b"), "<span-id>"),
    (re.compile(r"\b[0-9a-f]{8}\.\.\."), "<id>..."),
    (re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)?"), "<time>"),
    (re.compile(r"\b\d+(\.\d+)?( ?)(s|ms)\b"), r"<t>\2\3"),
    (re.compile(r"\b\d+ bytes\b"), "<n> bytes"),
]


def lectures() -> list[Path]:
    return sorted(p for p in ROOT.glob("s0*/l*.py"))


def mask(text: str, base: int = None) -> str:
    base = BASE if base is None else base
    PORTMASK = lambda text: PORT.sub(lambda m: f"<port {int(m[0]) - base}>" if 0 <= int(m[0]) - base < 60 else m[0], text)
    for rx, rep in MASKS:
        text = rx.sub(rep, text)
    return PORTMASK(text)          # after the ids, or a digit group inside an id could look like a port


def run(script: Path) -> str:
    p = subprocess.run([sys.executable, str(script)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    return p.stdout + (f"[exit {p.returncode}]\n" if p.returncode else "")


def expected_path(script: Path) -> Path:
    return EXPECTED / script.relative_to(ROOT).with_suffix(".txt")


def check(script: Path, update=False, quiet=False) -> bool:
    out = run(script)
    exp = expected_path(script)
    if update:
        exp.parent.mkdir(parents=True, exist_ok=True)
        exp.write_text(out, encoding="utf-8")
        print(f"updated  {exp.relative_to(ROOT)}")
        return True
    if not exp.exists():
        print(f"NO EXPECTED FILE for {script.name}")
        return False
    def keep(text, base):
        return [l for l in mask(text, base).splitlines() if not l.strip().startswith("~")]
    a, b = keep(exp.read_text(encoding="utf-8"), 9100), keep(out, BASE)
    if a == b:
        print(f"MATCH    {script.relative_to(ROOT)}")
        return True
    print(f"DIFFERENT {script.relative_to(ROOT)}")
    if not quiet:
        print("\n".join(difflib.unified_diff(a, b, "expected", "yours", lineterm="", n=1)))
    return False


def main(argv):
    update = "--update" in argv
    args = [a for a in argv if not a.startswith("--")]
    targets = lectures() if "--all" in argv else [ROOT / a for a in args]
    if not targets:
        print(__doc__)
        return 2
    ok = sum(check(t, update, quiet="--all" in argv) for t in targets)
    if len(targets) > 1:
        print(f"{ok}/{len(targets)} lectures match the expected output")
    return 0 if ok == len(targets) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
