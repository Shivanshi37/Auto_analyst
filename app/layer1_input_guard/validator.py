"""
validator.py

Validates the request before the pipeline runs.

- The question must be a string within the length limits; surrounding
  whitespace is removed.
- The verification mode must be one of the five that
  VerificationStrategy defines.

An invalid value is rejected with HTTP 400.
"""

import re

from fastapi import HTTPException


class InputValidator:
    """
    Centralized input validation system.

    Why use a class?
    ----------------
    Groups validation logic together.

    Benefits:
    - reusable
    - maintainable
    - scalable
    - easier testing

    Future Expansion:
    -----------------
    Later this class may validate:
    - user IDs
    - uploaded files
    - URLs
    - document metadata
    - search filters
    - AI agent parameters
    """

    # =====================================
    # Query Validation Limits
    # =====================================
    #
    # Prevent:
    # - empty prompts
    # - spam
    # - huge LLM payloads
    # - memory abuse
    #
    MIN_QUERY_LENGTH = 3

    MAX_QUERY_LENGTH = 1000

    # =====================================
    # Allowed Verification Modes
    # =====================================
    #
    # hard:
    #     strict verification
    #
    # soft:
    #     faster lightweight verification
    #
    ALLOWED_MODES = [
        "strict",
        "hard",
        "balanced",
        "soft",
        "permissive"
    ]

    @classmethod
    def validate_query(cls, query: str) -> str:
        """
        Validate and sanitize user query.

        Steps:
        ------
        1. Check query exists
        2. Remove extra whitespace
        3. Normalize spaces
        4. Validate length
        5. Return cleaned query

        Args:
            query:
                Raw user input

        Returns:
            Cleaned query string
        """

        # =====================================
        # Check Missing Query
        # =====================================
        #
        # Example invalid input:
        # None
        # ""
        #
        if not query:

            raise HTTPException(
                status_code=400,
                detail={
                    "status": "error",
                    "message": "Query cannot be empty."
                }
            )

        # =====================================
        # Remove Leading/Trailing Spaces
        # =====================================
        #
        # Example:
        # "   hello world   "
        #
        # becomes:
        # "hello world"
        #
        cleaned_query = query.strip()

        # =====================================
        # Normalize Multiple Spaces
        # =====================================
        #
        # Example:
        # "hello     world"
        #
        # becomes:
        # "hello world"
        #
        cleaned_query = re.sub(
            r"\s+",
            " ",
            cleaned_query
        )

        # =====================================
        # Minimum Length Validation
        # =====================================
        #
        # Prevent meaningless tiny prompts.
        #
        # Example invalid:
        # "a"
        #
        if len(cleaned_query) < cls.MIN_QUERY_LENGTH:

            raise HTTPException(
                status_code=400,
                detail={
                    "status": "error",
                    "message": (
                        f"Query must be at least "
                        f"{cls.MIN_QUERY_LENGTH} characters."
                    )
                }
            )

        # =====================================
        # Maximum Length Validation
        # =====================================
        #
        # Prevent:
        # - prompt flooding
        # - DOS attempts
        # - extremely expensive AI requests
        #
        if len(cleaned_query) > cls.MAX_QUERY_LENGTH:

            raise HTTPException(
                status_code=400,
                detail={
                    "status": "error",
                    "message": (
                        f"Query exceeds "
                        f"{cls.MAX_QUERY_LENGTH} characters."
                    )
                }
            )

        # =====================================
        # Return Sanitized Query
        # =====================================
        return cleaned_query

    @classmethod
    def validate_verification_mode(
        cls,
        mode: str
    ) -> str:
        """
        Validate verification mode.

        Steps:
        ------
        1. Normalize text
        2. Convert to lowercase
        3. Validate allowed values

        Args:
            mode:
                User-selected verification mode

        Returns:
            Normalized valid mode
        """

        # =====================================
        # Check Missing Mode
        # =====================================
        #
        # Fallback to default mode.
        #
        if not mode:
            return "hard"

        # =====================================
        # Normalize Input
        # =====================================
        #
        # Example:
        # " HARD "
        #
        # becomes:
        # "hard"
        #
        mode = mode.lower().strip()

        # =====================================
        # Validate Allowed Modes
        # =====================================
        if mode not in cls.ALLOWED_MODES:

            raise HTTPException(
                status_code=400,
                detail={
                    "status": "error",
                    "message": (
                        "verification_mode must be one of "
                        f"{cls.ALLOWED_MODES}"
                    )
                }
            )

        # =====================================
        # Return Valid Mode
        # =====================================
        return mode
