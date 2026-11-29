"""Centralized handling for unexpected application errors."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette import status

logger = logging.getLogger(__name__)


async def handle_unexpected_exception(
    _request: Request, exc: Exception
) -> JSONResponse:
    """Log only safe error metadata; never serialize exception or request contents."""
    metadata = {"exception_type": type(exc).__name__}
    request_id = getattr(_request.state, "request_id", None)
    if request_id:
        metadata["request_id"] = request_id
    logger.error("Unhandled application exception", extra=metadata)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
        headers={"X-Request-ID": _request.state.request_id}
        if getattr(_request.state, "request_id", None)
        else None,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the shared unexpected-error handler to a FastAPI application."""

    app.add_exception_handler(Exception, handle_unexpected_exception)
