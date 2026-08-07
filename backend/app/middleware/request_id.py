"""
Request ID middleware — injects a unique request ID into every request
and attaches it to the response headers.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import get_logger, set_request_id

logger = get_logger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Assigns a UUID to every incoming request.
    - Reads X-Request-ID from the request header (if provided by a reverse proxy).
    - Generates a new UUID if not present.
    - Attaches to the logging context via contextvars.
    - Returns the ID in the X-Request-ID response header.
    """

    async def dispatch(self, request: Request, call_next: Any) -> Response:  # noqa: ANN401
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())
        set_request_id(request_id)

        logger.debug(
            "Request started",
            method=request.method,
            path=request.url.path,
            client=request.client.host if request.client else "unknown",
        )

        response: Response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request_id

        logger.debug(
            "Request completed",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
        )

        return response
