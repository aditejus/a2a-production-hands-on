"""A small agent-card linter: the checks we run before an agent card goes live.

Each rule returns a finding (level, message). 'error' = callers will break or pick the wrong agent,
'warn' = callers will work but your agent is harder to find or trust.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

def safe_url(url: str) -> bool:
    """https anywhere, plain http only on this machine (the exact host name, so localhost.evil.com is not local)."""
    u = urlparse(url)
    return u.scheme == "https" or (u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1"))


SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def lint(card: dict) -> list[tuple[str, str]]:
    f: list[tuple[str, str]] = []
    if not card.get("name"):
        f.append(("error", "card has no name"))
    if len(card.get("description", "")) < 30:
        f.append(("warn", "description is shorter than 30 characters: say what the agent does and for whom"))
    if not SEMVER.match(card.get("version", "")):
        f.append(("error", f"version '{card.get('version', '')}' is not MAJOR.MINOR.PATCH"))
    ifaces = card.get("supportedInterfaces", [])
    if not ifaces:
        f.append(("error", "no supportedInterfaces: callers do not know where to send requests"))
    for i in ifaces:
        if not i.get("url", "").startswith(("http://", "https://")):
            f.append(("error", f"interface url '{i.get('url')}' is not an http(s) URL"))
        elif not safe_url(i["url"]):
            f.append(("error", f"interface {i['url']} uses plain http on a network: use https"))
    skills = card.get("skills", [])
    if not skills:
        f.append(("error", "no skills: nobody can tell what to ask this agent"))
    ids = [s.get("id") for s in skills]
    if len(ids) != len(set(ids)):
        f.append(("error", "two skills share the same id"))
    for s in skills:
        if len(s.get("description", "")) < 30:
            f.append(("warn", f"skill '{s.get('id')}': description under 30 characters"))
        if not s.get("examples"):
            f.append(("warn", f"skill '{s.get('id')}': no examples (routers and LLMs use them to pick you)"))
        if not s.get("tags"):
            f.append(("warn", f"skill '{s.get('id')}': no tags"))
    if not card.get("defaultInputModes") or not card.get("defaultOutputModes"):
        f.append(("warn", "input/output modes missing: say text/plain and/or application/json"))
    if not card.get("securitySchemes"):
        f.append(("warn", "no securitySchemes: callers cannot tell how to authenticate"))
    return f


def score(findings) -> int:
    """100 minus 25 per error and 5 per warning (never below 0)."""
    return max(0, 100 - 25 * sum(l == "error" for l, _ in findings) - 5 * sum(l == "warn" for l, _ in findings))
