"""Request metadata without raw URLs, identities, addresses, bodies or tokens."""

import logging
from time import monotonic
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)


class RequestMetadataMiddleware:
    """Generate an unspoofable correlation ID; log only matched route templates."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started = monotonic()
        status_code = 500

        async def send_metadata(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if k.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_metadata)
        finally:
            route = scope.get("route")
            method = scope.get("method")
            logger.info(
                "Request completed",
                extra={
                    "request_id": request_id,
                    "request_method": method
                    if method
                    in {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
                    else "OTHER",
                    "route_template": getattr(route, "path", None) or "unmatched",
                    "status_code": status_code,
                    "duration_ms": round((monotonic() - started) * 1000, 2),
                },
            )
