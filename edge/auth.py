"""
auth.py

Purpose:
--------
Handles API authentication for incoming requests.

Why Authentication Matters:
---------------------------
Without authentication:
- Anyone can access your API
- Bots can spam expensive AI endpoints
- Unauthorized users can misuse resources
- API abuse becomes difficult to stop

This module ensures only trusted clients
can access protected endpoints.

Current Authentication Strategy:
--------------------------------
- Simple API key authentication
- API key sent in request headers
- Key stored securely in .env file

Good For:
---------
- MVP projects
- Internal tools
- Small production apps
- Testing environments

Future Upgrade Options:
-----------------------
Later this can evolve into:
- JWT Authentication
- OAuth 2.0
- Auth0
- Firebase Auth
- Supabase Auth
- Role-based access control
- Multi-user authentication
"""

import hmac
import os
import logging

from fastapi import Header, HTTPException
from dotenv import load_dotenv


# =====================================
# Logger
# =====================================
#
# Used for:
# - authentication monitoring
# - debugging
# - security auditing
logger = logging.getLogger(__name__)


# =====================================
# Load Environment Variables
# =====================================
#
# Reads variables from:
# .env file
#
# Example:
# AUTO_ANALYST_API_KEY=mysecretkey
#
load_dotenv()


# =====================================
# Load Valid API Key
# =====================================
#
# Reads secret API key from environment.
#
# NEVER hardcode secrets directly in code.
#
# BAD:
# VALID_API_KEY = "mysecretkey"
#
# GOOD:
# Store inside .env
#
VALID_API_KEY = os.getenv("AUTO_ANALYST_API_KEY")


# =====================================
# Authentication Dependency
# =====================================
#
# This function is used as a FastAPI dependency.
#
# Example:
#
# @router.post("/analyze")
# async def analyze(
#     _: bool = Depends(verify_api_key)
# ):
#     ...
#
# FastAPI automatically:
# - reads request headers
# - injects x_api_key value
#
async def verify_api_key(
    x_api_key: str = Header(default=None)
):
    """
    Verify incoming API key.

    Expected Header:
    ----------------
    x-api-key: your_secret_key

    Flow:
    -----
    1. Read API key from headers
    2. Check if key exists
    3. Check server configuration
    4. Compare keys
    5. Allow or reject request

    Returns:
    --------
    True if authentication succeeds
    """

    # =====================================
    # Check Missing API Key
    # =====================================
    #
    # Client did not provide:
    # x-api-key header
    #
    # Example:
    #
    # Missing:
    # POST /analyze
    #
    # Correct:
    # x-api-key: mysecretkey
    #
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

    # =====================================
    # Check Server Configuration
    # =====================================
    #
    # If API key is not configured in .env,
    # authentication cannot work.
    #
    # This is a server-side issue,
    # not client fault.
    #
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

    # =====================================
    # Validate API Key
    # =====================================
    #
    # Compare incoming key with
    # server's valid secret key.
    #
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

    # =====================================
    # Authentication Success
    # =====================================
    #
    # Request is trusted.
    #
    return True