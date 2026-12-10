"""
rate_limiter.py

Purpose:
--------
Protects the API from abuse and excessive traffic.

Why Rate Limiting Matters:
--------------------------
Without rate limiting:
- Users can spam requests
- Bots can overload the server
- Attackers can perform DOS attacks
- AI inference costs can become very expensive

This module limits how many requests a client
can make within a specific time window.

Current Strategy:
-----------------
- In-memory sliding window rate limiter
- Beginner-friendly implementation
- Fast and lightweight
- Good for local development and MVPs

Future Upgrade:
---------------
Later this can be upgraded to:
- Redis-based distributed limiter
- Token bucket algorithm
- API-key based limits
- User-tier limits (free/premium)
"""

import time
import logging

from threading import Lock
from fastapi import HTTPException, Request


# =====================================
# Logger
# =====================================
# Used for monitoring and debugging
logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Simple in-memory sliding window rate limiter.

    How It Works:
    -------------
    Each client (IP/API key) has a list
    of request timestamps.

    Example:
    --------
    Client requests at:
    [10s, 20s, 40s]

    If window = 60 seconds:
    We keep only recent timestamps.

    If request count exceeds limit:
    Block the request.
    """

    def __init__(
        self,
        max_requests: int = 10,
        window_seconds: int = 60
    ):
        """
        Initialize limiter configuration.

        Args:
            max_requests:
                Maximum requests allowed
                within time window.

            window_seconds:
                Time window duration.
        """

        # Maximum allowed requests
        self.max_requests = max_requests

        # Time window duration
        self.window_seconds = window_seconds

        # Dictionary storing request timestamps
        #
        # Structure:
        # {
        #     "client_ip": [timestamp1, timestamp2]
        # }
        #
        # Example:
        # {
        #     "192.168.1.1": [1710000000, 1710000020]
        # }
        self.request_logs = {}

        # Thread lock for safe concurrent access
        #
        # Why needed?
        # -----------
        # Multiple users may hit the API
        # at the same time.
        #
        # Lock prevents race conditions.
        self.lock = Lock()

    def is_allowed(self, client_id: str) -> bool:
        """
        Check whether client is allowed
        to make request.

        Flow:
        -----
        1. Get current time
        2. Remove expired timestamps
        3. Count recent requests
        4. Block if limit exceeded
        5. Otherwise allow request

        Args:
            client_id:
                Usually user IP or API key

        Returns:
            True  -> Request allowed
            False -> Rate limit exceeded
        """

        # Current UNIX timestamp
        current_time = time.time()

        # Lock critical section
        #
        # Prevent simultaneous writes
        # to request_logs dictionary.
        with self.lock:

            # Create empty history
            # if client seen first time
            if client_id not in self.request_logs:
                self.request_logs[client_id] = []

            # =====================================
            # Remove Old Requests
            # =====================================
            #
            # Keep only timestamps inside
            # the active time window.
            #
            # Example:
            # If current time = 100
            # window = 60
            #
            # Remove timestamps older than:
            # 100 - 60 = 40
            #
            # So timestamps below 40 expire.
            self.request_logs[client_id] = [
                timestamp
                for timestamp in self.request_logs[client_id]
                if current_time - timestamp < self.window_seconds
            ]

            # =====================================
            # Memory Cleanup
            # =====================================
            #
            # If no timestamps remain,
            # remove client entry completely.
            #
            # Prevents memory leak.
            if not self.request_logs[client_id]:

                del self.request_logs[client_id]

                # Recreate empty list
                self.request_logs[client_id] = []

            # =====================================
            # Check Request Limit
            # =====================================
            #
            # If request count already reached
            # maximum allowed limit:
            #
            # Block request.
            if len(self.request_logs[client_id]) >= self.max_requests:

                logger.warning(
                    f"Rate limit exceeded for client={client_id}"
                )

                return False

            # =====================================
            # Store Current Request
            # =====================================
            #
            # Since request is allowed,
            # add current timestamp.
            self.request_logs[client_id].append(current_time)

            return True


# =====================================
# Global Rate Limiter Instance
# =====================================
#
# Shared across entire FastAPI app.
#
# Current Policy:
# ----------------
# Max 10 requests per minute.
rate_limiter = RateLimiter(
    max_requests=10,
    window_seconds=60
)


# =====================================
# FastAPI Dependency Function
# =====================================
#
# This function can be attached
# to routes using:
#
# Depends(check_rate_limit)
#
# Example:
#
# @router.post("/analyze")
# async def analyze(
#     request: Request,
#     _: bool = Depends(check_rate_limit)
# ):
#     ...
#
async def check_rate_limit(request: Request):
    """
    FastAPI dependency for enforcing
    rate limits.

    Flow:
    -----
    1. Extract client IP
    2. Check request count
    3. Allow or block request
    """

    # =====================================
    # Extract Client IP
    # =====================================
    #
    # Why x-forwarded-for?
    # --------------------
    # In production, apps usually run behind:
    # - Nginx
    # - Cloudflare
    # - Load balancers
    #
    # Real client IP is forwarded
    # using this header.
    forwarded = request.headers.get("x-forwarded-for")

    client_ip = (
        forwarded.split(",")[0]
        if forwarded
        else request.client.host
    )

    # =====================================
    # Check Limit
    # =====================================
    allowed = rate_limiter.is_allowed(client_ip)

    # =====================================
    # Block Request if Exceeded
    # =====================================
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

    # Request allowed
    return True