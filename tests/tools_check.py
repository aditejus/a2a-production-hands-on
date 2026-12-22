import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("check", Path(__file__).resolve().parents[1] / "tools" / "check.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check, lectures = _mod.check, _mod.lectures
