"""Small builders around the official A2A Python SDK (a2a-sdk 1.x, A2A protocol 1.0).

make_card(...)  -> an AgentCard with one interface per binding (JSONRPC and/or HTTP+JSON)
make_app(...)   -> a Starlette app: the public card + the A2A endpoints, optional push notifications,
                   optional REST binding, optional extra middleware.
"""
from __future__ import annotations

import httpx
from starlette.applications import Starlette

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes, create_rest_routes
from a2a.server.tasks import (BasePushNotificationSender, InMemoryPushNotificationConfigStore,
                              InMemoryTaskStore)
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill


def skill(id: str, name: str, description: str, tags: list[str], examples: list[str]) -> AgentSkill:
    return AgentSkill(id=id, name=name, description=description, tags=tags, examples=examples)


def make_card(name: str, description: str, base_url: str, skills: list[AgentSkill], *, version="1.0.0",
              streaming=False, push=False, rest=False, extended=False, output_modes=None, **extra) -> AgentCard:
    interfaces = [AgentInterface(protocol_binding="JSONRPC", protocol_version="1.0", url=base_url + "/")]
    if rest:
        interfaces.append(AgentInterface(protocol_binding="HTTP+JSON", protocol_version="1.0",
                                         url=base_url + "/rest"))
    return AgentCard(
        name=name, description=description, version=version,
        supported_interfaces=interfaces,
        capabilities=AgentCapabilities(streaming=streaming, push_notifications=push,
                                       extended_agent_card=extended),
        default_input_modes=["text/plain", "application/json"],
        default_output_modes=output_modes or ["text/plain", "application/json"],
        skills=skills, **extra)


def make_app(card: AgentCard, executor, *, task_store=None, push=False, rest=False, middleware=(),
             extended_card=None, push_url_validator=None, context_builder=None) -> Starlette:
    kw = {}
    if push:
        store = InMemoryPushNotificationConfigStore()
        kw["push_config_store"] = store
        kw["push_sender"] = BasePushNotificationSender(httpx.AsyncClient(timeout=5), store,
                                                       push_url_validator=push_url_validator)
    if push_url_validator is not None:
        kw["push_url_validator"] = push_url_validator
    if extended_card is not None:
        kw["extended_agent_card"] = extended_card
    handler = DefaultRequestHandler(agent_executor=executor, task_store=task_store or InMemoryTaskStore(),
                                    agent_card=card, **kw)
    routes = create_agent_card_routes(card) + create_jsonrpc_routes(handler, rpc_url="/",
                                                                    context_builder=context_builder)
    if rest:
        routes += create_rest_routes(handler, path_prefix="/rest", context_builder=context_builder)
    app = Starlette(routes=routes)
    for mw, opts in middleware:
        app.add_middleware(mw, **opts)
    app.state.handler = handler
    return app
