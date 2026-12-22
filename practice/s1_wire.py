"""Practice 1 (after section 1): speak A2A with plain JSON.   Check:  uv run practice/check.py 1
Pure Python, no A2A library: build the request, then read the reply."""


def build_request(text: str, message_id: str, request_id: int = 1) -> dict:
    """The JSON-RPC body for one SendMessage call (look at lecture 1.2's request)."""
    raise NotImplementedError("your code here")


def read_reply(reply: dict) -> tuple[str, dict]:
    """From a JSON-RPC reply holding a message: (all text parts joined with a space, the first data part or {})."""
    raise NotImplementedError("your code here")
