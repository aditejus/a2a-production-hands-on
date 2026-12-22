import httpx
import pytest

from a2alab.client import request


@pytest.fixture
def asgi():
    """An httpx client wired straight into a Starlette app: real A2A requests, no port, no network."""
    def make(app):
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent")
    return make


def rpc(method, params, id=1):
    return {"jsonrpc": "2.0", "id": id, "method": method, "params": params}


def send(text=None, data=None, **kw):
    from google.protobuf.json_format import MessageToDict
    return rpc("SendMessage", MessageToDict(request(text, data, **kw)))
