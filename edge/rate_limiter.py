"""
In-memory sliding-window rate limiter, used as a FastAPI dependency.

State is kept per process, so limits are not shared between workers.
"""

import time
import logging

from threading import Lock
from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Sliding-window limiter keyed by client id.

    Keeps the timestamps of each client's recent requests and rejects
    a request once max_requests of them fall inside the window.
    """

    def __init__(
        self,
        max_requests: int = 10,
        window_seconds: int = 60
    ):
        """Set the request limit and the window length in seconds."""

        self.max_requests = max_requests

        self.window_seconds = window_seconds

        # client id -> timestamps of its requests inside the window
        self.request_logs = {}

        # Guards request_logs against concurrent access.
        self.lock = Lock()

    def is_allowed(self, client_id: str) -> bool:
        """Allow and record the request unless the client is over its limit."""

        current_time = time.time()

        with self.lock:
            if client_id not in self.request_logs:
                self.request_logs[client_id] = []

            # Drop timestamps that have left the window.
            self.request_logs[client_id] = [
                timestamp
                for timestamp in self.request_logs[client_id]
                if current_time - timestamp < self.window_seconds
            ]

            if not self.request_logs[client_id]:
                del self.request_logs[client_id]

                self.request_logs[client_id] = []

            if len(self.request_logs[client_id]) >= self.max_requests:
                logger.warning(
                    f"Rate limit exceeded for client={client_id}"
                )

                return False

            self.request_logs[client_id].append(current_time)

            return True


rate_limiter = RateLimiter(
    max_requests=10,
    window_seconds=60
)


async def check_rate_limit(request: Request):
    """FastAPI dependency: raise 429 when the client is over its limit."""

    # Behind a proxy or load balancer the client address is the first
    # entry of x-forwarded-for.
    forwarded = request.headers.get("x-forwarded-for")

    client_ip = (
        forwarded.split(",")[0]
        if forwarded
        else request.client.host
    )

    allowed = rate_limiter.is_allowed(client_ip)

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "status": "error",
                "message": "Rate limit exceeded",
                "allowed_requests": rate_limiter.max_requests,
                "window_seconds": rate_limiter.window_seconds
            }
        )

    return True
