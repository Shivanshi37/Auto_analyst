"""
API-key authentication for the gateway routes.

The client sends the key in the x-api-key header; it is compared with
AUTO_ANALYST_API_KEY from the environment (.env).
"""

import hmac
import os
import logging

from fastapi import Header, HTTPException
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

load_dotenv()

VALID_API_KEY = os.getenv("AUTO_ANALYST_API_KEY")


async def verify_api_key(
    x_api_key: str = Header(default=None)
):
    """
    FastAPI dependency that checks the x-api-key header.

    401 if the header is missing, 500 if the server has no key
    configured, 403 if the key does not match.
    """

    if not x_api_key:
        logger.warning(
            "Authentication failed: Missing API key"
        )

        raise HTTPException(
            status_code=401,
            detail={
                "status": "error",
                "message": "API key missing"
            }
        )

    if not VALID_API_KEY:
        logger.error(
            "Server API key not configured"
        )

        raise HTTPException(
            status_code=500,
            detail={
                "status": "error",
                "message": "Server API key not configured"
            }
        )

    # compare_digest takes the same time whether or not the keys
    # match, so response timing cannot be used to guess the key.
    if not hmac.compare_digest(
        x_api_key.encode(),
        VALID_API_KEY.encode()
    ):
        logger.warning(
            "Authentication failed: Invalid API key"
        )

        raise HTTPException(
            status_code=403,
            detail={
                "status": "error",
                "message": "Invalid API key"
            }
        )

    return True
