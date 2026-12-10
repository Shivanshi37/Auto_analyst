"""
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
    """Validation of the query text and the verification mode."""

    # Bounds on the question length; the upper bound caps the prompt
    # size sent to the LLM.
    MIN_QUERY_LENGTH = 3

    MAX_QUERY_LENGTH = 1000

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
        Return the query with whitespace trimmed and collapsed.

        Raises HTTP 400 if it is empty or outside the length limits.
        """

        if not query:
            raise HTTPException(
                status_code=400,
                detail={
                    "status": "error",
                    "message": "Query cannot be empty."
                }
            )

        cleaned_query = query.strip()

        cleaned_query = re.sub(
            r"\s+",
            " ",
            cleaned_query
        )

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

        return cleaned_query

    @classmethod
    def validate_verification_mode(
        cls,
        mode: str
    ) -> str:
        """
        Return the mode lower-cased; a missing mode defaults to "hard".

        Raises HTTP 400 for a mode that is not in ALLOWED_MODES.
        """

        if not mode:
            return "hard"

        mode = mode.lower().strip()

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

        return mode
