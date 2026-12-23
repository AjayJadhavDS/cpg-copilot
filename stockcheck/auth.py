"""ID-token helpers so one Cloud Run service can call another PRIVATE Cloud Run service.

How it works: Cloud Run gives every service an identity (its service account). Asking the
metadata server for an "ID token" with audience = <target service URL> returns a signed
proof of "I am <service account>, and I mean to call <target>". The target's Cloud Run
front door checks that proof and the Invoker permission before letting the request in.

Switched on only when ID_TOKEN_AUTH=true (set on Cloud Run). Locally it does nothing, so
local testing keeps working with plain http://127.0.0.1 services.
"""
import asyncio
import os
import time
from urllib.parse import urlsplit

import google.auth.transport.requests
import google.oauth2.id_token
import httpx

ENABLED = os.getenv("ID_TOKEN_AUTH", "").lower() == "true"
_cache: dict[str, tuple[str, float]] = {}      # audience -> (token, expires_at)


def audience_of(url: str) -> str:
    """https://host/any/path  ->  https://host   (Cloud Run expects the service root URL)."""
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def get_id_token(audience: str) -> str:
    token, expires = _cache.get(audience, ("", 0.0))
    if time.time() > expires:        # tokens last ~1 hour; refresh a little early
        token = google.oauth2.id_token.fetch_id_token(
            google.auth.transport.requests.Request(), audience)
        _cache[audience] = (token, time.time() + 45 * 60)
    return token


def mcp_headers_for(url: str):
    """header_provider for McpToolset: adds the Authorization header to every MCP call."""
    aud = audience_of(url)

    async def provider(_ctx) -> dict[str, str]:
        if not ENABLED:
            return {}
        return {"Authorization": f"Bearer {await asyncio.to_thread(get_id_token, aud)}"}
    return provider


class IdTokenAuth(httpx.Auth):
    """httpx auth plug-in: adds a fresh ID token to every request (used for A2A calls)."""

    async def async_auth_flow(self, request):
        if ENABLED:
            token = await asyncio.to_thread(get_id_token, audience_of(str(request.url)))
            request.headers["Authorization"] = f"Bearer {token}"
        yield request
