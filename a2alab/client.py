"""Client helpers: open a client from an agent's URL, send text or data, print what comes back."""
from __future__ import annotations

import contextlib
import json

import httpx
from google.protobuf.json_format import MessageToDict

from a2a.client import ClientConfig, create_client
from a2a.helpers import get_data_parts, get_text_parts, new_data_part, new_message, new_text_part
from a2a.types import Role, SendMessageConfiguration, SendMessageRequest, TaskState

STATE = {v: k.removeprefix("TASK_STATE_").lower().replace("_", "-") for k, v in TaskState.items()}


@contextlib.asynccontextmanager
async def open_client(base_url: str, *, streaming=False, headers=None, bindings=None, interceptors=None,
                      timeout=30.0, push_config=None, polling=False):
    hc = httpx.AsyncClient(timeout=timeout, headers=headers or {})
    try:
        cfg = ClientConfig(streaming=streaming, httpx_client=hc, supported_protocol_bindings=bindings or [],
                           push_notification_config=push_config, polling=polling)
        client = await create_client(base_url, client_config=cfg, interceptors=interceptors)
        yield client
        await client.close()
    finally:
        await hc.aclose()


def user_message(text: str | None = None, data=None, task_id=None, context_id=None, message_id=None):
    parts = []
    if text:
        parts.append(new_text_part(text))
    if data is not None:
        parts.append(new_data_part(data))
    m = new_message(parts, context_id=context_id, task_id=task_id, role=Role.ROLE_USER)
    if message_id:
        m.message_id = message_id
    return m


def request(text=None, data=None, *, task_id=None, context_id=None, message_id=None, return_immediately=False,
            metadata=None) -> SendMessageRequest:
    req = SendMessageRequest(message=user_message(text, data, task_id, context_id, message_id))
    if return_immediately:
        req.configuration.CopyFrom(SendMessageConfiguration(return_immediately=True))
    if metadata:
        req.metadata.update(metadata)
    return req


def as_dict(msg) -> dict:
    return MessageToDict(msg, preserving_proto_field_name=False)


def parts_text(parts) -> str:
    out = list(get_text_parts(parts))
    out += [json.dumps(d, sort_keys=True) for d in get_data_parts(parts)]
    return " | ".join(out)


def describe(resp) -> str:
    """One readable line per StreamResponse (message, task, status update or artifact update)."""
    kind = resp.WhichOneof("payload")
    if kind == "message":
        return f"message  : {parts_text(resp.message.parts)}"
    if kind == "task":
        t = resp.task
        line = f"task     : state={STATE[t.status.state]}"
        if t.status.HasField("message"):
            line += f" note='{parts_text(t.status.message.parts)}'"
        if t.artifacts:
            line += f" artifacts={[a.name for a in t.artifacts]}"
        return line
    if kind == "status_update":
        s = resp.status_update.status
        note = f" '{parts_text(s.message.parts)}'" if s.HasField("message") else ""
        return f"status   : {STATE[s.state]}{note}"
    if kind == "artifact_update":
        a = resp.artifact_update
        flags = (" (append)" if a.append else "") + (" (last)" if a.last_chunk else "")
        return f"artifact : {a.artifact.name}{flags}: {parts_text(a.artifact.parts)}"
    return f"{kind}: {resp}"
