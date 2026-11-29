"""Pure ASGI middleware: security headers and request body size limit.

Kept dependency-free so they wrap every response (including error envelopes).
"""
from __future__ import annotations

import json
from typing import Any, Awaitable, Callable, Dict, List

Scope = Dict[str, Any]
Message = Dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]

SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"x-frame-options", b"DENY"),
    # default-src 'self' alone would block every inline style attribute the UI relies on
    # (React style={{}} props + recharts) — allow them explicitly for same-origin serving.
    (b"content-security-policy", b"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"),
]

_OVERRIDABLE = {k for k, _ in SECURITY_HEADERS} | {b"strict-transport-security"}


class SecurityHeadersMiddleware:
    """Adds baseline hardening headers to every HTTP response. HSTS is only emitted
    when the deployment is configured as HTTPS (cookie_secure=true) — sending it over
    plain HTTP would pin browsers to a broken scheme."""

    def __init__(self, app: Callable, cookie_secure: bool = False):
        self.app = app
        self.cookie_secure = cookie_secure

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        extra = list(SECURITY_HEADERS)
        if self.cookie_secure:
            extra.append((b"strict-transport-security", b"max-age=31536000"))

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                existing = [(k, v) for k, v in message.get("headers", []) if k.lower() not in _OVERRIDABLE]
                message = dict(message)
                message["headers"] = existing + extra
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RequestSizeLimitMiddleware:
    """Rejects request bodies larger than `max_bytes` with a 413 envelope.

    Buffers the body (bounded by max_bytes) so chunked/unknown-length requests are
    also covered; Content-Length fast path is avoided on purpose to keep behavior uniform.
    """

    def __init__(self, app: Callable, max_bytes: int = 1_000_000):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        messages: List[Message] = []
        total = 0
        exceeded = False
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] != "http.request":
                break
            total += len(message.get("body", b"") or b"")
            if total > self.max_bytes:
                exceeded = True
                break
            if not message.get("more_body", False):
                break

        if exceeded:
            body = json.dumps({
                "error": {
                    "code": "payload_too_large",
                    "message": f"Request body exceeds the {self.max_bytes} byte limit",
                    "details": None,
                }
            }).encode("utf-8")
            response_start = {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
            await send(response_start)
            await send({"type": "http.response.body", "body": body})
            return

        index = 0

        async def replay_receive() -> Message:
            # Replay the buffered body once, then delegate to the original receive so
            # streaming responses can still observe http.disconnect / late messages.
            nonlocal index
            if index < len(messages):
                msg = messages[index]
                index += 1
                return msg
            return await receive()

        await self.app(scope, replay_receive, send)
