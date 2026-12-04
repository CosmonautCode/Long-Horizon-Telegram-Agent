"""Console security as one pure-ASGI middleware (streaming responses are not buffered).

1. Host allowlist: blocks DNS-rebinding attacks from other websites.
2. Writes to /api need a same-origin ``Origin`` (when sent) and a JSON body:
   a plain HTML form on another site cannot send either.
3. Optional admin token: when ``ADMIN_TOKEN`` is set, every page and API call
   needs the session cookie that ``/api/v1/auth/login`` sets.
4. Security headers, including a strict Content-Security-Policy.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from http.cookies import SimpleCookie

from pydantic import SecretStr
from starlette.types import ASGIApp, Message, Receive, Scope, Send

__all__ = [
    "COOKIE",
    "LOOPBACK",
    "SecurityMiddleware",
    "hostname",
    "session_value",
    "token_matches",
]

COOKIE = "hyena_session"
LOOPBACK = frozenset({"127.0.0.1", "localhost", "[::1]"})
_UNSAFE = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_OPEN_PATHS = ("/health/", "/static/", "/login", "/api/v1/auth/")
_CSP = (
    b"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    b"img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
    b"form-action 'self'"
)
_HEADERS = [
    (b"content-security-policy", _CSP),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
]


def session_value(token: str) -> str:
    return hashlib.sha256(f"hyena:{token}".encode()).hexdigest()


def token_matches(given: str, expected: SecretStr | None) -> bool:
    """Constant-time comparison. ``False`` when no admin token is configured."""
    if expected is None:
        return False
    return hmac.compare_digest(given.encode(), expected.get_secret_value().encode())


def hostname(value: str) -> str:
    """The lower-case host of ``host[:port]``, ``[ipv6]:port`` or an origin URL."""
    value = value.split("://", 1)[-1].split("/", 1)[0].strip().lower()
    if value.startswith("["):
        return value[: value.find("]") + 1]
    return value.split(":", 1)[0]


class SecurityMiddleware:
    def __init__(self, app: ASGIApp, *, allowed_hosts: set[str], admin_token: str | None):
        self._app = app
        self._hosts = {h.strip().lower() for h in allowed_hosts if h.strip()}
        self._session = session_value(admin_token) if admin_token else None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        refusal = self._refusal(scope, dict(scope.get("headers", [])))
        if (
            refusal is not None
            and refusal[1] == "login_required"
            and not scope["path"].startswith("/api/")
        ):
            await _redirect(send, "/login")
            return
        if refusal is not None:
            await _respond(send, *refusal)
            return

        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).extend(_HEADERS)
            await send(message)

        await self._app(scope, receive, with_headers)

    def _refusal(self, scope: Scope, headers: dict[bytes, bytes]) -> tuple[int, str, str] | None:
        host = hostname(headers.get(b"host", b"").decode("latin-1"))
        if host not in self._hosts:
            return 400, "bad_host", f"host '{host}' is not allowed"
        path, method = scope["path"], scope["method"]
        if self._session and not path.startswith(_OPEN_PATHS):
            cookie = SimpleCookie(headers.get(b"cookie", b"").decode("latin-1"))
            value = cookie[COOKIE].value if COOKIE in cookie else ""
            if not hmac.compare_digest(value, self._session):
                return 401, "login_required", "log in with the admin token"
        if method in _UNSAFE and path.startswith("/api/"):
            origin = headers.get(b"origin", b"").decode("latin-1")
            if origin and hostname(origin) not in self._hosts:
                return 403, "cross_origin", "cross-origin writes are not allowed"
            length = int(headers.get(b"content-length", b"0") or 0)
            kind = headers.get(b"content-type", b"").decode("latin-1").lower()
            if length and not kind.startswith("application/json"):
                return 415, "json_required", "send JSON with Content-Type: application/json"
        return None


async def _respond(send: Send, status: int, code: str, message: str) -> None:
    body = json.dumps({"error": {"code": code, "message": message}}).encode()
    start = {
        "type": "http.response.start",
        "status": status,
        "headers": [(b"content-type", b"application/json"), *_HEADERS],
    }
    await send(start)
    await send({"type": "http.response.body", "body": body})


async def _redirect(send: Send, location: str) -> None:
    headers = [(b"location", location.encode()), *_HEADERS]
    await send({"type": "http.response.start", "status": 303, "headers": headers})
    await send({"type": "http.response.body", "body": b""})
