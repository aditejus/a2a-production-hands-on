"""Server-side auth for A2A agents (plain Starlette, no paid identity provider needed).

KEYS maps a secret to (caller name, scopes). In production the secret check would be a JWT/OAuth2 token
validated against your identity provider; the shape of the code stays the same:
  1) AuthenticationMiddleware turns the header into request.user  (the A2A SDK passes it to your agent
     as context.call_context.user)
  2) RequireAuth answers 401 for every A2A call without a valid caller (the agent card stays public)
"""
from __future__ import annotations

import hmac

from starlette.authentication import (AuthCredentials, AuthenticationBackend, BaseUser, SimpleUser)
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from a2a.types import (APIKeySecurityScheme, HTTPAuthSecurityScheme, SecurityRequirement, SecurityScheme,
                       StringList)

PUBLIC_PATHS = {"/.well-known/agent-card.json"}

# demo secrets, local only. Real ones come from a secret store / environment.
KEYS = {
    "planner-token-123": ("trip-planner", {"travel:read", "travel:book"}),
    "app-token-321": ("travel-app", {"travel:read", "travel:book"}),
    "viewer-token-456": ("dashboard", {"travel:read"}),
    "admin-token-789": ("ops-admin", {"travel:read", "travel:book", "travel:refund"}),
}


class KeyBackend(AuthenticationBackend):
    async def authenticate(self, conn):
        auth = conn.headers.get("authorization", "")
        secret = auth.removeprefix("Bearer ").strip() if auth.startswith("Bearer ") else conn.headers.get("x-api-key")
        # compare against every key in constant time (a dictionary lookup would leak timing)
        found = [v for k, v in KEYS.items() if hmac.compare_digest(k.encode(), (secret or "").encode())]
        if not found:
            return None
        name, scopes = found[0]
        return AuthCredentials(sorted(scopes)), SimpleUser(name)


class RequireAuth(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path not in PUBLIC_PATHS and not request.user.is_authenticated:
            return JSONResponse({"error": "unauthenticated: send Authorization: Bearer <token> or X-API-Key"},
                                status_code=401)
        return await call_next(request)


# Starlette runs the LAST added middleware first, so RequireAuth is listed before AuthenticationMiddleware.
MIDDLEWARE = [(RequireAuth, {}), (AuthenticationMiddleware, {"backend": KeyBackend()})]


def scopes_of(context) -> set[str]:
    """Scopes of the caller of this A2A request (inside an AgentExecutor)."""
    auth = context.call_context.state.get("auth") if context.call_context else None
    return set(auth.scopes) if auth else set()


def need(scope: str, scopes) -> None:
    """Call this on the line before an action. No scope, no action."""
    if scope not in scopes:
        raise PermissionError(scope)


def security_fields() -> dict:
    """What to put on the AgentCard so clients know HOW to authenticate."""
    return {
        "security_schemes": {
            "bearer": SecurityScheme(http_auth_security_scheme=HTTPAuthSecurityScheme(
                scheme="Bearer", description="Token from your identity provider")),
            "apiKey": SecurityScheme(api_key_security_scheme=APIKeySecurityScheme(
                location="header", name="X-API-Key", description="Service key for machine callers")),
        },
        "security_requirements": [SecurityRequirement(schemes={"bearer": StringList(list=[])}),
                                  SecurityRequirement(schemes={"apiKey": StringList(list=[])})],
    }
